import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

BASE_DIR = Path(__file__).parent
DOCUMENTS_DIR = BASE_DIR / "documents"
VECTOR_DB_DIR = BASE_DIR / "vector_db"
LOG_FILE = BASE_DIR / "logs" / "retrieval_log.jsonl"

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# The embedding model cuts off input at 256 tokens. 800 characters stays under that.
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

# Chunks are short, so 6 is still a small prompt. With 4, the lockout steps were
# missed for "What must I do before starting a repair?" (ranked 5th).
TOP_K = 6
# Chunks below this cosine similarity are dropped. See eval/evaluate.py.
MIN_SIMILARITY = 0.25
