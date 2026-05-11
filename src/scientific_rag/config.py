"""Shared configuration for the scientific-rag project.

All values can be overridden via environment variables (loaded from `.env`
if present).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- Paths ---------------------------------------------------------------
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
DATA_DIR: Path = PROJECT_ROOT / "data"
PAPERS_DIR: Path = Path(os.getenv("PAPERS_DIR", str(DATA_DIR / "papers")))
CHROMA_DIR: Path = Path(os.getenv("CHROMA_DIR", str(DATA_DIR / "chroma_db")))

# --- Vector store --------------------------------------------------------
COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "scientific_papers")

# --- Embeddings ----------------------------------------------------------
EMBEDDING_MODEL: str = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)

# --- Chunking ------------------------------------------------------------
CHUNK_SIZE: int = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP: int = int(os.getenv("CHUNK_OVERLAP", "150"))

# --- Retrieval -----------------------------------------------------------
TOP_K: int = int(os.getenv("TOP_K", "4"))

# --- LLM (custom OpenAI-compatible endpoint) -----------------------------
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://llm.alem.ai/v1")
GEMMA_MODEL: str = os.getenv("GEMMA_MODEL", "gemma4")
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))
LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "1024"))

# --- arXiv ---------------------------------------------------------------
ARXIV_QUERY: str = os.getenv(
    "ARXIV_QUERY",
    '(cat:cs.AI OR cat:cs.LG) AND (abs:"Machine Learning" OR abs:"LLM" OR abs:"RAG")',
)
ARXIV_MAX_RESULTS: int = int(os.getenv("ARXIV_MAX_RESULTS", "50"))


# --- System prompt -------------------------------------------------------
RAG_SYSTEM_PROMPT: str = (
    "You are a scientific assistant for question answering over a collection "
    "of machine-learning research papers.\n"
    "Answer the user's question **using ONLY the information contained in "
    "the provided context** below.\n"
    "Strict rules:\n"
    "  1. If the context does not contain the answer, reply exactly: "
    "\"I don't know based on the provided context.\"\n"
    "  2. Do NOT use any prior knowledge that is not in the context.\n"
    "  3. Do NOT invent citations, numbers, authors, or results.\n"
    "  4. Quote or paraphrase only what is supported by the context, and be "
    "concise (max ~6 sentences unless the question requires more detail).\n"
    "  5. When helpful, mention the source document name in parentheses.\n"
)
