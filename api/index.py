"""HTTP API. Each browser session gets its own Pinecone namespace."""
import os
import re
import sys

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from google.genai import errors
from pydantic import BaseModel, Field
from pypdf.errors import PyPdfError

load_dotenv()  # local development; Vercel provides real environment variables
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _lib.generator import answer_question  # noqa: E402
from _lib.ingest import delete_document, get_index, ingest_pdf  # noqa: E402
from _lib.retriever import load_chunks  # noqa: E402

MAX_BYTES = 4 * 1024 * 1024  # stays under Vercel's 4.5 MB request limit
MAX_DOCS = 3                 # per session, protects the free quota

app = FastAPI()


def session_namespace(x_session_id: str = Header()) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", x_session_id):
        raise HTTPException(400, "Invalid session ID.")
    return x_session_id


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    doc_names: list[str] | None = None


class DeleteRequest(BaseModel):
    doc_name: str


@app.exception_handler(errors.APIError)
def gemini_error(request: Request, error: errors.APIError):
    busy = error.code == 429
    message = ("Free quota reached. Please try again in a minute." if busy
               else "The AI service failed. Please try again.")
    return JSONResponse({"detail": message}, status_code=429 if busy else 502)


def summarize_documents(namespace: str) -> list[dict]:
    docs = {}
    for _, meta in load_chunks(get_index(), namespace, None):
        name = meta["doc_name"]
        doc = docs.setdefault(name, {"doc_name": name, "chunks": 0})
        doc["chunks"] += 1
    return sorted(docs.values(), key=lambda d: d["doc_name"])


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/documents")
def documents(namespace: str = Depends(session_namespace)):
    return {"documents": summarize_documents(namespace)}


@app.post("/api/ingest")
def ingest(file: UploadFile = File(), namespace: str = Depends(session_namespace)):
    # Square brackets would break the [doc_name, p. X] citation format.
    name = re.sub(r"[\[\]]", "_", os.path.basename(file.filename or "document.pdf"))
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "PDF is larger than 4 MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "Please upload a PDF file.")
    names = [d["doc_name"] for d in summarize_documents(namespace)]
    if name not in names and len(names) >= MAX_DOCS:
        raise HTTPException(400, f"Limit of {MAX_DOCS} documents reached. Delete one first.")
    try:
        chunks = ingest_pdf(data, name, namespace)
    except PyPdfError:
        raise HTTPException(400, "This PDF could not be read.")
    except ValueError as error:
        raise HTTPException(400, str(error))
    return {"doc_name": name, "chunks": chunks}


@app.post("/api/chat")
def chat(body: ChatRequest, namespace: str = Depends(session_namespace)):
    return answer_question(body.question, namespace, doc_names=body.doc_names)


@app.post("/api/delete")
def delete(body: DeleteRequest, namespace: str = Depends(session_namespace)):
    return {"deleted_chunks": delete_document(body.doc_name, namespace)}