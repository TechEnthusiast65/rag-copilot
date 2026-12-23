import sys

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, "api")
from _lib.generator import answer_question

while question := input("\nQuestion (Enter to quit): "):
    result = answer_question(question, "local-test")
    print("\n" + result["answer"])
    print("Cited pages:", [c["page"] for c in result["citations"]])