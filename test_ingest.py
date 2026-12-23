from pathlib import Path
import sys

from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, "api")
from _lib.ingest import ingest_pdf

data = Path("sample.pdf").read_bytes()
print("Chunks stored:", ingest_pdf(data, "sample.pdf", "local-test"))