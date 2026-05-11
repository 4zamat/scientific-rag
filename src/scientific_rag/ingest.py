"""PDF ingestion: extract text from arXiv papers and chunk it for the
vector store.

Usage (module):
    from scientific_rag.ingest import load_and_chunk_papers
    chunks = load_and_chunk_papers(Path("./data/papers"))
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Iterable

import fitz  # PyMuPDF
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import config

logger = logging.getLogger(__name__)


# Pattern that matches common "References" / "Bibliography" section headers.
# Used to trim the reference list (and everything after it) before chunking.
_REFERENCES_PATTERN = re.compile(
    r"\n\s*(references|bibliography)\s*\n",
    flags=re.IGNORECASE,
)


def _clean_text(text: str) -> str:
    """Collapse weird whitespace produced by PDF extraction."""
    # Repair words split across line breaks: "trans-\nformer" -> "transformer"
    text = re.sub(r"-\n(\w)", r"\1", text)
    # Collapse single newlines inside paragraphs into spaces.
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    # Squash runs of whitespace.
    text = re.sub(r"[ \t]+", " ", text)
    # Strip excessive blank lines.
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _strip_references(text: str) -> str:
    """Drop the References / Bibliography section if we can find it."""
    matches = list(_REFERENCES_PATTERN.finditer(text))
    if not matches:
        return text
    # Use the last occurrence — earlier matches may appear inside the body.
    cut = matches[-1].start()
    return text[:cut].rstrip()


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract cleaned text from a single PDF, ignoring the reference list."""
    parts: list[str] = []
    with fitz.open(pdf_path) as doc:
        for page in doc:
            parts.append(page.get_text("text"))
    raw = "\n".join(parts)
    cleaned = _clean_text(raw)
    return _strip_references(cleaned)


def iter_pdf_files(papers_dir: Path) -> Iterable[Path]:
    yield from sorted(papers_dir.glob("*.pdf"))


def load_and_chunk_papers(
    papers_dir: Path | str | None = None,
    *,
    chunk_size: int = config.CHUNK_SIZE,
    chunk_overlap: int = config.CHUNK_OVERLAP,
) -> list[Document]:
    """Load all PDFs from ``papers_dir`` and split them into LangChain
    :class:`Document` chunks with rich metadata.
    """
    papers_path = Path(papers_dir) if papers_dir else config.PAPERS_DIR
    if not papers_path.exists():
        raise FileNotFoundError(
            f"Papers directory does not exist: {papers_path}. "
            "Run `python download_arxiv.py` first."
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    all_chunks: list[Document] = []
    pdf_files = list(iter_pdf_files(papers_path))
    logger.info("Found %d PDF files in %s", len(pdf_files), papers_path)

    for pdf_path in pdf_files:
        try:
            text = extract_text_from_pdf(pdf_path)
        except Exception as exc:  # noqa: BLE001 - we want to skip bad PDFs
            logger.warning("Failed to read %s: %s", pdf_path.name, exc)
            continue
        if not text.strip():
            logger.warning("No text extracted from %s, skipping", pdf_path.name)
            continue
        base_doc = Document(
            page_content=text,
            metadata={
                "source": pdf_path.name,
                "path": str(pdf_path),
            },
        )
        chunks = splitter.split_documents([base_doc])
        for i, chunk in enumerate(chunks):
            chunk.metadata["chunk_index"] = i
            chunk.metadata["chunk_count"] = len(chunks)
        all_chunks.extend(chunks)
        logger.info("%s -> %d chunks", pdf_path.name, len(chunks))

    logger.info("Produced %d chunks total", len(all_chunks))
    return all_chunks
