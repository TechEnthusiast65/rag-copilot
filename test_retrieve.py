import sys

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, "api")
from _lib.retriever import retrieve

question = input("Question: ")
for mode in ("dense", "hybrid"):
    print(f"\n--- {mode} ---")
    for r in retrieve(question, "local-test", mode=mode, top_k=3):
        print(f"p.{r['page']}  score={r['score']}  {r['text'][:80]}")