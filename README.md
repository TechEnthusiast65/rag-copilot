# RAG Copilot: grounded multi-PDF Q&A

**Live demo:** https://rag-copilot-five.vercel.app
Ask questions about your PDFs and get answers with page citations. Click a citation to read the retrieved passage. If the documents don’t contain the answer, the app says so.

## Architecture

```mermaid
flowchart LR
  A[PDF upload] --> B[Page-wise overlapping chunks] --> C[Gemini embeddings] --> D[(Pinecone, one namespace per session)]
  Q[Question] --> E[Dense search] --> G[Reciprocal Rank Fusion]
  Q --> F[BM25 keyword search] --> G
  D --> E
  D --> F
  G --> H[Gemini, sources only] --> I[Answer with citations]
```

**Stack:** React, Vite, Tailwind CSS, FastAPI, Pinecone, Gemini API, Vercel.

## Evaluation

30 questions (25 answerable, 5 unanswerable) on one 10-page PDF (`sample.pdf`, 12 chunks).

| Metric | Dense only | Hybrid (RRF) |
|---|---|---|
| Hit Rate@1 | 0.800 | 0.840 |
| Hit Rate@5 | 1.000 | 1.000 |
| MRR@5 | 0.893 | 0.920 |
| Answer accuracy | 0.920 | 0.960 |
| Faithfulness | 0.913 | 0.958 |
| Correct refusals | 1.000 | 1.000 |

Hybrid was slightly ahead, but the differences amount to one or two questions, so this set is too small to show that it is better in general.

- **Hit Rate and MRR** are measured at page level.
- **Answer accuracy** is a keyword match against the expected answer.
- **Faithfulness** is judged by the same model that writes the answers, over answers that were not refusals.

One failure both methods share: a list of font sizes runs across a page break, so page-wise chunking separates the last items from their heading, and the model refuses to name the biggest size.

## Run locally

Create `.env` from `.env.example`, then:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn index:app --app-dir api --reload --port 8000
```

In a second terminal:

```powershell
npm install
npm run dev
```

To rerun the evaluation: `python api\_lib\eval.py`

## Limitations

- Text PDFs only (no OCR), up to 3 files of 4 MB each per session.
- BM25 loads all of a session’s chunks on every question, which suits small collections only.
- Session IDs separate visitors’ data but are not authentication. Don’t upload private documents.
