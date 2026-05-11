"""Steps 1 & 2 — parse the PDFs and build the persistent Chroma index.

Usage:
    python ingest.py
    python ingest.py --reset           # default: drops the old collection
    python ingest.py --no-reset        # append to existing index
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Make ``src/`` importable when running as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from scientific_rag import config  # noqa: E402
from scientific_rag.ingest import load_and_chunk_papers  # noqa: E402
from scientific_rag.vector_store import build_vector_store  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("ingest")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--papers-dir",
        type=Path,
        default=config.PAPERS_DIR,
        help="Directory of source PDFs (default: %(default)s).",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=config.CHUNK_SIZE,
        help="Target chunk size in characters (default: %(default)s).",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=config.CHUNK_OVERLAP,
        help="Chunk overlap in characters (default: %(default)s).",
    )
    reset_group = parser.add_mutually_exclusive_group()
    reset_group.add_argument(
        "--reset",
        dest="reset",
        action="store_true",
        help="Drop the existing Chroma collection before indexing (default).",
    )
    reset_group.add_argument(
        "--no-reset",
        dest="reset",
        action="store_false",
        help="Append to the existing Chroma collection.",
    )
    parser.set_defaults(reset=True)
    args = parser.parse_args()

    logger.info("Loading + chunking PDFs from %s", args.papers_dir)
    chunks = load_and_chunk_papers(
        args.papers_dir,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
    )
    if not chunks:
        logger.error("No chunks produced; aborting.")
        sys.exit(1)

    logger.info("Building vector store at %s", config.CHROMA_DIR)
    build_vector_store(chunks, reset=args.reset)
    logger.info("Done. Collection %r ready.", config.COLLECTION_NAME)


if __name__ == "__main__":
    main()
