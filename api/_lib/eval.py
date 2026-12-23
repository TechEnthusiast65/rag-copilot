"""Compare dense-only retrieval with hybrid (RRF) retrieval on a golden set.

python api/_lib/eval.py --retrieval-only   (no LLM calls)
python api/_lib/eval.py                    (full run)
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

API_DIR = Path(__file__).resolve().parents[1]
ROOT = API_DIR.parent
sys.path.insert(0, str(API_DIR))
load_dotenv(ROOT / ".env")

from _lib.generator import REFUSAL, build_prompt, generate  # noqa: E402
from _lib.ingest import get_gemini, get_index, ingest_pdf  # noqa: E402
from _lib.retriever import load_chunks, retrieve  # noqa: E402

NAMESPACE = "eval-sample"
CACHE_FILE = ROOT / "eval_cache.json"
PAUSE = 5  # seconds between LLM calls, to respect the free-tier rate limit
cache = json.loads(CACHE_FILE.read_text("utf-8")) if CACHE_FILE.exists() else {}


def cached(kind: str, prompt: str, call) -> str:
    """Never pay quota twice for the same prompt; a rerun resumes where it stopped."""
    key = hashlib.sha1(f"{os.environ['GEMINI_MODEL']}|{kind}|{prompt}".encode()).hexdigest()
    if key not in cache:
        time.sleep(PAUSE)
        cache[key] = call(prompt)
        CACHE_FILE.write_text(json.dumps(cache), "utf-8")
    return cache[key]


def judge(prompt: str) -> str:
    client = get_gemini()  # keep a reference, or it closes mid-request
    response = client.models.generate_content(
        model=os.environ["GEMINI_MODEL"], contents=prompt)
    return response.text or "NO"


def is_faithful(answer: str, sources: list[dict]) -> bool:
    context = "\n\n".join(s["text"] for s in sources)
    prompt = ("Is every claim in the ANSWER supported by the SOURCES? "
              "Reply with only YES or NO.\n\n"
              f"SOURCES:\n{context}\n\nANSWER:\n{answer}")
    return cached("judge", prompt, judge).strip().upper().startswith("YES")


def ensure_indexed():
    if load_chunks(get_index(), NAMESPACE, None):
        return
    count = ingest_pdf((ROOT / "sample.pdf").read_bytes(), "sample.pdf", NAMESPACE)
    for _ in range(30):  # wait until Pinecone lists the new vectors
        if len(load_chunks(get_index(), NAMESPACE, None)) == count:
            return
        time.sleep(2)
    raise RuntimeError("Index not ready. Run the script again.")


def average(values: list) -> str:
    return f"{sum(values) / len(values):.3f}" if values else "-"


def evaluate(dataset: list[dict], mode: str, with_llm: bool) -> dict:
    scores = {"Hit Rate@1": [], "Hit Rate@5": [], "MRR@5": []}
    if with_llm:
        scores.update({"Answer accuracy": [], "Faithfulness": [], "Correct refusals": []})

    for number, item in enumerate(dataset, start=1):
        sources = retrieve(item["question"], NAMESPACE, mode=mode, top_k=5)
        if item["pages"]:
            rank = next((i for i, s in enumerate(sources, 1) if s["page"] in item["pages"]), 0)
            scores["Hit Rate@1"].append(rank == 1)
            scores["Hit Rate@5"].append(rank > 0)
            scores["MRR@5"].append(1 / rank if rank else 0)
            if rank != 1:
                print(f"  [{mode}] Q{number} right page at rank {rank or 'none'}: {item['question']}")
        if not with_llm:
            continue

        answer = cached("answer", build_prompt(item["question"], sources), generate)
        refused = REFUSAL in answer
        if not item["pages"]:
            scores["Correct refusals"].append(refused)
            continue
        correct = any(e.lower() in answer.lower() for e in item["expect"])
        scores["Answer accuracy"].append(correct)
        if not correct:
            print(f"  [{mode}] Q{number} answer to check: {answer[:100]}")
        if not refused:  # a refusal makes no claims to verify
            scores["Faithfulness"].append(is_faithful(answer, sources))
    return {name: average(values) for name, values in scores.items()}


def main():
    with_llm = "--retrieval-only" not in sys.argv
    dataset = json.loads((ROOT / "eval_dataset.json").read_text("utf-8"))
    ensure_indexed()
    results = {mode: evaluate(dataset, mode, with_llm) for mode in ("dense", "hybrid")}

    lines = ["| Metric | Dense only | Hybrid (RRF) |", "|---|---|---|"]
    lines += [f"| {m} | {results['dense'][m]} | {results['hybrid'][m]} |" for m in results["dense"]]
    table = "\n".join(lines)
    print(f"\n{len(dataset)} questions\n\n{table}")
    (ROOT / "eval_results.md").write_text(table + "\n", "utf-8")


if __name__ == "__main__":
    main()
