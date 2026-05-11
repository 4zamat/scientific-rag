"""Step 0 — Download 50 recent ML / LLM / RAG papers from arXiv.

Searches `cs.AI` and `cs.LG` for the configured keywords and saves the
PDFs to ``./data/papers``.  Re-runs are idempotent: a PDF that is
already on disk is not re-downloaded.

Usage:
    python download_arxiv.py             # default 50 papers
    python download_arxiv.py --limit 20  # smaller batch
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import arxiv

# Make ``src/`` importable when running as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from scientific_rag import config  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("download_arxiv")


def _safe_filename(paper_id: str) -> str:
    """arXiv IDs may contain slashes for old papers; replace them."""
    return paper_id.replace("/", "_") + ".pdf"


def _download_one(result: "arxiv.Result", target: Path, retries: int = 3) -> bool:
    """Download a single paper, retrying on partial/network failures."""
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            result.download_pdf(dirpath=str(target.parent), filename=target.name)
            if target.exists() and target.stat().st_size > 0:
                return True
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            logger.warning(
                "  attempt %d/%d failed for %s: %s",
                attempt,
                retries,
                target.name,
                exc,
            )
            # Clean any partial file before retrying.
            if target.exists() and target.stat().st_size == 0:
                target.unlink(missing_ok=True)
            time.sleep(2.0 * attempt)
    logger.warning("Giving up on %s after %d attempts (%s)", target.name, retries, last_exc)
    return False


def download_papers(
    *,
    query: str = config.ARXIV_QUERY,
    max_results: int = config.ARXIV_MAX_RESULTS,
    out_dir: Path = config.PAPERS_DIR,
    sleep_seconds: float = 1.5,
    retries: int = 3,
    overfetch_factor: float = 1.6,
) -> list[Path]:
    """Download up to ``max_results`` PDFs into ``out_dir``.

    Because arXiv's PDF CDN occasionally returns partial responses, we
    over-fetch result rows (``overfetch_factor`` * ``max_results``) and
    retry each download up to ``retries`` times. We stop as soon as we
    have ``max_results`` successful downloads.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    fetch_n = int(max_results * overfetch_factor)
    client = arxiv.Client(page_size=50, delay_seconds=3.0, num_retries=5)
    search = arxiv.Search(
        query=query,
        max_results=fetch_n,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    logger.info(
        "Querying arXiv: %s (target %d papers, fetching %d candidates)",
        query,
        max_results,
        fetch_n,
    )
    downloaded: list[Path] = []
    for i, result in enumerate(client.results(search), start=1):
        if len(downloaded) >= max_results:
            break
        paper_id = result.get_short_id()
        filename = _safe_filename(paper_id)
        target = out_dir / filename
        if target.exists() and target.stat().st_size > 0:
            logger.info(
                "[%d/%d] cached: %s",
                len(downloaded) + 1,
                max_results,
                filename,
            )
            downloaded.append(target)
            continue
        logger.info(
            "[%d/%d] downloading %s -- %s",
            len(downloaded) + 1,
            max_results,
            paper_id,
            result.title[:80].strip().replace("\n", " "),
        )
        if _download_one(result, target, retries=retries):
            downloaded.append(target)
        time.sleep(sleep_seconds)

    logger.info("Downloaded %d/%d papers to %s", len(downloaded), max_results, out_dir)
    return downloaded


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=config.ARXIV_MAX_RESULTS,
        help="Maximum number of papers to download (default: %(default)s).",
    )
    parser.add_argument(
        "--query",
        default=config.ARXIV_QUERY,
        help="arXiv search query.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=config.PAPERS_DIR,
        help="Destination directory for PDFs.",
    )
    args = parser.parse_args()
    download_papers(query=args.query, max_results=args.limit, out_dir=args.out_dir)


if __name__ == "__main__":
    main()
