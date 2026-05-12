# Defense presentation

Slide deck for the thesis defense of **Scientific Paper RAG**.

| File | Use |
| --- | --- |
| [`scientific_rag_defense.pptx`](./scientific_rag_defense.pptx) | Editable PowerPoint deck — open in PowerPoint, Keynote, or Google Slides. |
| [`scientific_rag_defense.pdf`](./scientific_rag_defense.pdf) | Read-only PDF — use for projection if you don't want to risk slide-rendering differences. |
| `demo_answer.png`, `demo_sources.png`, `demo_fallback.png` | Streamlit UI screenshots embedded in the deck. Inputs to the generator script. |

## Outline (20 slides)

1. Title — Scientific Paper RAG (cover + headline numbers)
2. Agenda
3. Problem & Motivation — LLMs hallucinate; RAG grounds them
4. Goal & Deliverables — six pipeline stages
5. Technology Stack — data / indexing / generation / evaluation
6. System Architecture — offline + online lanes
7. Step 0 — Data Collection (arXiv)
8. Step 1 — Ingestion & Chunking
9. Step 2 — Vector Database (ChromaDB)
10. Step 3 — Custom LLM Wrapper + Strict Grounding
11. Step 4 — Streamlit UI: Grounded Answer (screenshot)
12. Step 4 — Sources Expander: Traceable Citations (screenshot)
13. Step 4 — Grounded Refusal: No Hallucinations (screenshot)
14. Step 5 — Evaluation: Three Metric Families
15. Evaluation Results — Faithfulness = 1.000
16. Key Design Decisions
17. Challenges & Solutions
18. Limitations & Future Work
19. Conclusion
20. Questions / Thank You

## Regenerating the deck

The deck is produced from a single Python script — edit, theme, or re-style
it however you like:

```bash
pip install python-pptx                 # one-time
python scripts/generate_defense_deck.py # writes presentation/scientific_rag_defense.pptx
```

Then (optionally) export a fresh PDF:

```bash
libreoffice --headless --convert-to pdf \
  --outdir presentation \
  presentation/scientific_rag_defense.pptx
```

## Talking points

For per-slide narration, expected committee questions, and prepared answers,
see [`../DEFENSE.md`](../DEFENSE.md).
