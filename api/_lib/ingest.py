"""PDF -> pages -> overlapping chunks -> Gemini embeddings -> Pinecone."""
import hashlib
import io
import math
import os
import time
import unicodedata

from google import genai
from google.genai import errors, types
from pinecone import Pinecone
from pypdf import PdfReader

CHUNK_SIZE = 1200      # characters
CHUNK_OVERLAP = 200    # characters shared by neighbouring chunks
MAX_CHUNKS = 200       # per PDF, protects the free quota
EMBED_BATCH = 20
EMBED_MODEL = "gemini-embedding-001"
EMBED_DIM = 768


def get_gemini() -> genai.Client:
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def get_index():
    pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    return pc.Index(os.environ["PINECONE_INDEX"])


def doc_prefix(doc_name: str) -> str:
    """Stable ASCII ID prefix, so all chunks of one PDF can be listed."""
    return hashlib.sha1(doc_name.encode("utf-8")).hexdigest()[:16] + "#"


def split_text(text: str) -> list[str]:
    """Fixed-size chunks with overlap, cut at a space where possible."""
    # NFKC turns ligatures such as "ﬁ" back into ordinary letters ("fi").
    text = " ".join(unicodedata.normalize("NFKC", text).split())
    chunks, start = [], 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            space = text.rfind(" ", start + CHUNK_SIZE // 2, end)
            if space != -1:
                end = space
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - CHUNK_OVERLAP
    return chunks


def parse_pdf(data: bytes, doc_name: str) -> list[dict]:
    """Chunk page by page, so every chunk has exactly one page to cite."""
    chunks = []
    for page_number, page in enumerate(PdfReader(io.BytesIO(data)).pages, start=1):
        for text in split_text(page.extract_text() or ""):
            chunks.append({
                "doc_name": doc_name,
                "page": page_number,
                "chunk_index": len(chunks),
                "text": text,
            })
    return chunks


def normalize(vector: list[float]) -> list[float]:
    """768-dim output is not unit length; normalise so dotproduct = cosine."""
    length = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / length for x in vector]


def embed_texts(texts: list[str], task_type: str) -> list[list[float]]:
    client = get_gemini()
    config = types.EmbedContentConfig(output_dimensionality=EMBED_DIM, task_type=task_type)
    vectors = []
    for i in range(0, len(texts), EMBED_BATCH):
        for attempt in range(3):
            try:
                result = client.models.embed_content(
                    model=EMBED_MODEL, contents=texts[i:i + EMBED_BATCH], config=config)
                break
            except errors.APIError as error:
                if error.code != 429 or attempt == 2:
                    raise
                time.sleep(10 * (attempt + 1))  # rate limited: wait, then retry
        vectors += [normalize(e.values) for e in result.embeddings]
    return vectors


def delete_document(doc_name: str, namespace: str) -> int:
    index = get_index()
    ids = [item.id
           for page in index.list(prefix=doc_prefix(doc_name), namespace=namespace)
           for item in page.vectors]
    if ids:
        index.delete(ids=ids, namespace=namespace)
    return len(ids)


def ingest_pdf(data: bytes, doc_name: str, namespace: str) -> int:
    """Index one PDF and return the number of chunks stored."""
    chunks = parse_pdf(data, doc_name)
    if not chunks:
        raise ValueError("No text found. Scanned PDFs are not supported.")
    if len(chunks) > MAX_CHUNKS:
        raise ValueError(f"PDF is too long ({len(chunks)} chunks, limit {MAX_CHUNKS}).")

    # Embed first: if this fails, the old copy of the document stays intact.
    vectors = embed_texts([c["text"] for c in chunks], "RETRIEVAL_DOCUMENT")

    delete_document(doc_name, namespace)  # re-upload replaces the old copy
    prefix = doc_prefix(doc_name)
    get_index().upsert(
        vectors=[{"id": f"{prefix}{c['chunk_index']}", "values": v, "metadata": c}
                 for c, v in zip(chunks, vectors)],
        namespace=namespace,
        batch_size=50,
        show_progress=False,
    )
    return len(chunks)