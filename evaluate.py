"""Step 5 — Evaluate the RAG pipeline against a ground-truth file.

The ground-truth file is a JSON list of objects::

    [
        {"question": "...", "expected_answer": "..."},
        ...
    ]

For each question we run the RAG pipeline and compute:
  * ROUGE-1, ROUGE-2, ROUGE-L  (HuggingFace ``evaluate`` / rouge_score)
  * BERTScore (precision / recall / F1)
  * RAGAS Faithfulness
  * RAGAS Answer Relevancy

Per-row results are written to a CSV (default ``evaluation_results.csv``)
and aggregate means are printed to the console.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import pandas as pd

# Make ``src/`` importable when running as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from scientific_rag import config  # noqa: E402
from scientific_rag.llm import AlemChatLLM  # noqa: E402
from scientific_rag.rag import build_rag_chain  # noqa: E402
from scientific_rag.vector_store import get_embeddings  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("evaluate")


# --------------------------------------------------------------------- IO


def load_ground_truth(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(
            f"Ground-truth file not found: {path}. Provide one with "
            "fields 'question' and 'expected_answer'."
        )
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("ground_truth.json must be a list of objects")
    cleaned: list[dict[str, str]] = []
    for i, row in enumerate(data):
        if "question" not in row or "expected_answer" not in row:
            raise ValueError(
                f"Row {i} is missing 'question' or 'expected_answer'"
            )
        cleaned.append(
            {
                "question": str(row["question"]).strip(),
                "expected_answer": str(row["expected_answer"]).strip(),
            }
        )
    return cleaned


# --------------------------------------------------------------- RAG calls


def run_pipeline(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    pipeline = build_rag_chain(top_k=config.TOP_K)
    results: list[dict[str, Any]] = []
    for i, row in enumerate(rows, start=1):
        question = row["question"]
        expected = row["expected_answer"]
        logger.info("[%d/%d] %s", i, len(rows), question[:80])
        try:
            res = pipeline.invoke(question)
            answer = res.answer
            contexts = [d.page_content for d in res.source_documents]
            sources = [d.metadata.get("source", "?") for d in res.source_documents]
        except Exception as exc:  # noqa: BLE001
            logger.exception("Pipeline failed on question %d", i)
            answer = f"[ERROR] {exc}"
            contexts = []
            sources = []
        results.append(
            {
                "question": question,
                "expected_answer": expected,
                "generated_answer": answer,
                "contexts": contexts,
                "sources": sources,
            }
        )
    return results


# --------------------------------------------------------------- Metrics


def compute_rouge(predictions: list[str], references: list[str]) -> list[dict[str, float]]:
    """Compute ROUGE-1/2/L per sample."""
    try:
        from rouge_score import rouge_scorer
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("rouge_score is required: pip install rouge-score") from exc
    scorer = rouge_scorer.RougeScorer(
        ["rouge1", "rouge2", "rougeL"], use_stemmer=True
    )
    out: list[dict[str, float]] = []
    for pred, ref in zip(predictions, references):
        scores = scorer.score(ref, pred)
        out.append(
            {
                "rouge1": scores["rouge1"].fmeasure,
                "rouge2": scores["rouge2"].fmeasure,
                "rougeL": scores["rougeL"].fmeasure,
            }
        )
    return out


def compute_bertscore(
    predictions: list[str], references: list[str], lang: str = "en"
) -> list[dict[str, float]]:
    """Compute BERTScore precision / recall / F1 per sample."""
    try:
        from bert_score import score as bert_score  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("bert-score is required: pip install bert-score") from exc
    P, R, F1 = bert_score(predictions, references, lang=lang, rescale_with_baseline=False)
    return [
        {"bertscore_p": float(p), "bertscore_r": float(r), "bertscore_f1": float(f1)}
        for p, r, f1 in zip(P.tolist(), R.tolist(), F1.tolist())
    ]


def compute_ragas(rows: list[dict[str, Any]]) -> list[dict[str, float]]:
    """Compute RAGAS Faithfulness and Answer Relevancy.

    Returns a list of per-row dicts. If RAGAS cannot run (e.g. missing
    optional dep, or evaluator LLM errors), we fall back to NaNs.
    """
    try:
        from datasets import Dataset
        from ragas import evaluate as ragas_evaluate
        from ragas.embeddings import LangchainEmbeddingsWrapper
        from ragas.llms import LangchainLLMWrapper
        from ragas.metrics import answer_relevancy, faithfulness
    except ImportError as exc:  # pragma: no cover
        logger.warning("RAGAS dependencies unavailable: %s", exc)
        return [{"faithfulness": float("nan"), "answer_relevancy": float("nan")} for _ in rows]

    judge_llm = LangchainLLMWrapper(AlemChatLLM())
    judge_embeddings = LangchainEmbeddingsWrapper(get_embeddings())

    dataset = Dataset.from_dict(
        {
            "question": [r["question"] for r in rows],
            "answer": [r["generated_answer"] for r in rows],
            "contexts": [r["contexts"] or [""] for r in rows],
            "ground_truth": [r["expected_answer"] for r in rows],
        }
    )

    try:
        ragas_result = ragas_evaluate(
            dataset,
            metrics=[faithfulness, answer_relevancy],
            llm=judge_llm,
            embeddings=judge_embeddings,
            raise_exceptions=False,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("RAGAS evaluation failed: %s", exc)
        return [{"faithfulness": float("nan"), "answer_relevancy": float("nan")} for _ in rows]

    df = ragas_result.to_pandas()
    out: list[dict[str, float]] = []
    for _, r in df.iterrows():
        out.append(
            {
                "faithfulness": float(r.get("faithfulness", float("nan"))),
                "answer_relevancy": float(r.get("answer_relevancy", float("nan"))),
            }
        )
    # Pad with NaNs if RAGAS dropped rows.
    while len(out) < len(rows):
        out.append({"faithfulness": float("nan"), "answer_relevancy": float("nan")})
    return out


# --------------------------------------------------------------- Main


def evaluate_all(
    ground_truth_path: Path,
    output_csv: Path,
    *,
    skip_ragas: bool = False,
    skip_bertscore: bool = False,
) -> pd.DataFrame:
    rows = load_ground_truth(ground_truth_path)
    logger.info("Loaded %d ground-truth rows from %s", len(rows), ground_truth_path)

    rag_rows = run_pipeline(rows)
    preds = [r["generated_answer"] for r in rag_rows]
    refs = [r["expected_answer"] for r in rag_rows]

    logger.info("Computing ROUGE...")
    rouge_scores = compute_rouge(preds, refs)

    if skip_bertscore:
        bert_scores = [
            {
                "bertscore_p": float("nan"),
                "bertscore_r": float("nan"),
                "bertscore_f1": float("nan"),
            }
            for _ in rag_rows
        ]
    else:
        logger.info("Computing BERTScore (this may download a model the first time)...")
        bert_scores = compute_bertscore(preds, refs)

    if skip_ragas:
        ragas_scores = [
            {"faithfulness": float("nan"), "answer_relevancy": float("nan")}
            for _ in rag_rows
        ]
    else:
        logger.info("Computing RAGAS faithfulness + answer_relevancy...")
        ragas_scores = compute_ragas(rag_rows)

    merged: list[dict[str, Any]] = []
    for rag, rouge, bert, rg in zip(rag_rows, rouge_scores, bert_scores, ragas_scores):
        merged.append(
            {
                "question": rag["question"],
                "expected_answer": rag["expected_answer"],
                "generated_answer": rag["generated_answer"],
                "sources": "; ".join(rag["sources"]),
                **rouge,
                **bert,
                **rg,
            }
        )

    df = pd.DataFrame(merged)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_csv, index=False)
    logger.info("Wrote %d rows to %s", len(df), output_csv)

    metric_cols = [
        "rouge1",
        "rouge2",
        "rougeL",
        "bertscore_p",
        "bertscore_r",
        "bertscore_f1",
        "faithfulness",
        "answer_relevancy",
    ]
    summary = df[metric_cols].mean(numeric_only=True)
    logger.info("Aggregate means:\n%s", summary.to_string())
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ground-truth",
        type=Path,
        default=Path("ground_truth.json"),
        help="Path to ground_truth.json (default: %(default)s).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("evaluation_results.csv"),
        help="CSV output path (default: %(default)s).",
    )
    parser.add_argument(
        "--skip-ragas",
        action="store_true",
        help="Skip RAGAS metrics (useful for offline / no-LLM runs).",
    )
    parser.add_argument(
        "--skip-bertscore",
        action="store_true",
        help="Skip BERTScore (useful in tightly constrained environments).",
    )
    args = parser.parse_args()
    evaluate_all(
        args.ground_truth,
        args.output,
        skip_ragas=args.skip_ragas,
        skip_bertscore=args.skip_bertscore,
    )


if __name__ == "__main__":
    main()
