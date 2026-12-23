"""Hybrid retrieval: dense vectors + BM25 keywords, fused with RRF."""
import re

from rank_bm25 import BM25Okapi

from .ingest import embed_texts, get_index

CANDIDATES = 20   # taken from each search before fusion
RRF_K = 60        # standard constant; softens the gap between top ranks
STOPWORDS = set("a an and are as at be by can do does for from how i in is it of on "
                "or that the this to was what when where which who why with".split())

def tokenize(text: str) -> list[str]:
    """Lowercase words; codes such as ABC-12, v2.5 or C_X_01 stay whole."""
    return re.findall(r"[a-z0-9]+(?:[._-][a-z0-9]+)*", text.lower())


def clean(metadata: dict) -> dict:
    """Pinecone returns numbers as floats; citations need integers."""
    return {**metadata,
            "page": int(metadata["page"]),
            "chunk_index": int(metadata["chunk_index"])}


def dense_search(index, query, namespace, doc_names):
    vector = embed_texts([query], "RETRIEVAL_QUERY")[0]
    response = index.query(
        vector=vector,
        top_k=CANDIDATES,
        namespace=namespace,
        include_metadata=True,
        filter={"doc_name": {"$in": doc_names}} if doc_names else None,
    )
    return [(match.id, clean(match.metadata)) for match in response.matches]


def load_chunks(index, namespace, doc_names):
    """Read every chunk in the namespace. Fine for a few PDFs, not millions."""
    ids = [item.id
           for page in index.list(namespace=namespace)
           for item in page.vectors]
    chunks = []
    for i in range(0, len(ids), 100):
        response = index.fetch(ids=ids[i:i + 100], namespace=namespace)
        chunks += [(key, clean(v.metadata)) for key, v in response.vectors.items()]
    if doc_names:
        chunks = [c for c in chunks if c[1]["doc_name"] in doc_names]
    return chunks


def keyword_search(chunks, query):
    words = set(tokenize(query)) - STOPWORDS
    if not chunks or not words:
        return []
    corpus = [tokenize(meta["text"]) for _, meta in chunks]
    scores = BM25Okapi(corpus).get_scores(list(words))
    # Keep only chunks sharing a word with the query. BM25 scores can be zero
    # or negative on tiny collections, so the score alone is not a safe test.
    hits = [i for i, tokens in enumerate(corpus) if words & set(tokens)]
    hits.sort(key=lambda i: scores[i], reverse=True)
    return [chunks[i] for i in hits[:CANDIDATES]]


def rrf(rankings):
    """Reciprocal Rank Fusion: score = sum of 1 / (k + rank) over the lists."""
    scores, found = {}, {}
    for ranking in rankings:
        for rank, (chunk_id, meta) in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (RRF_K + rank)
            found[chunk_id] = meta
    ordered = sorted(scores, key=scores.get, reverse=True)
    return [{**found[i], "score": round(scores[i], 5)} for i in ordered]


def retrieve(query, namespace, mode="hybrid", top_k=5, doc_names=None):
    """mode='dense' is the baseline that eval.py compares against."""
    index = get_index()
    rankings = [dense_search(index, query, namespace, doc_names)]
    if mode == "hybrid":
        chunks = load_chunks(index, namespace, doc_names)
        rankings.append(keyword_search(chunks, query))
    return rrf(rankings)[:top_k]