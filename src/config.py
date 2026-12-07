"""Paths and constants for the HDFC mutual fund FAQ demo."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# Keep HF weights under data/ so Render build artifacts include the model cache.
_HF_CACHE = ROOT / "data" / ".hf_cache"
if not os.getenv("HF_HOME"):
    _HF_CACHE.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HOME", str(_HF_CACHE))
    os.environ.setdefault("TRANSFORMERS_CACHE", str(_HF_CACHE))
    os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(_HF_CACHE))

SOURCES_CSV = ROOT / "data" / "sources.csv"
CHROMA_DIR = ROOT / "data" / "chroma"
COLLECTION_NAME = "hdfc_mf_faq"
# PRD: Hugging Face MiniLM — ingest + retrieval
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
TOP_K = 4
EDUCATION_URL = "https://www.amfiindia.com/investor-corner"

USE_LLM = os.getenv("USE_LLM", "false").strip().lower() in ("1", "true", "yes")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()

HF_TOKEN = os.getenv("HF_TOKEN", "").strip() or None
if HF_TOKEN:
    os.environ.setdefault("HF_TOKEN", HF_TOKEN)
    os.environ.setdefault("HUGGING_FACE_HUB_TOKEN", HF_TOKEN)