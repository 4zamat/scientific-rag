"""Persistent ChromaDB vector store powered by SBERT embeddings."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings

from . import config

logger = logging.getLogger(__name__)


def get_embeddings() -> HuggingFaceEmbeddings:
    """Build the SBERT embeddings used everywhere in the project."""
    return HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL,
        encode_kwargs={"normalize_embeddings": True},
    )


def get_vector_store(
    *,
    persist_directory: Path | str | None = None,
    collection_name: str | None = None,
) -> Chroma:
    """Open (or create) the persistent Chroma collection."""
    persist_dir = Path(persist_directory) if persist_directory else config.CHROMA_DIR
    persist_dir.mkdir(parents=True, exist_ok=True)
    return Chroma(
        collection_name=collection_name or config.COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=str(persist_dir),
    )


# ChromaDB enforces a max batch size (~5461 in current versions). We write
# in slightly-smaller batches so we are robust to that limit.
_CHROMA_BATCH_SIZE = 4096


def build_vector_store(
    chunks: Iterable[Document],
    *,
    persist_directory: Path | str | None = None,
    collection_name: str | None = None,
    reset: bool = True,
    batch_size: int = _CHROMA_BATCH_SIZE,
) -> Chroma:
    """Index ``chunks`` into the persistent Chroma collection.

    When ``reset=True`` we clear the existing collection first so re-running
    ingestion produces a clean state. Documents are added in batches of
    ``batch_size`` to stay under Chroma's max-batch-size guard.
    """
    store = get_vector_store(
        persist_directory=persist_directory,
        collection_name=collection_name,
    )
    if reset:
        try:
            store.reset_collection()
            logger.info("Reset existing Chroma collection")
        except Exception as exc:  # noqa: BLE001 - reset is best-effort
            logger.warning("Could not reset collection (continuing): %s", exc)

    chunks = list(chunks)
    if not chunks:
        logger.warning("No chunks to index")
        return store

    total = len(chunks)
    for start in range(0, total, batch_size):
        batch = chunks[start : start + batch_size]
        store.add_documents(batch)
        logger.info(
            "Indexed batch %d-%d / %d",
            start,
            start + len(batch),
            total,
        )

    logger.info(
        "Indexed %d chunks into collection %r at %s",
        total,
        collection_name or config.COLLECTION_NAME,
        persist_directory or config.CHROMA_DIR,
    )
    return store
