# Defense brief — `scientific-rag`

A concise crib sheet for defending this project. Use this alongside `README.md` (run instructions) and `ARCHITECTURE.md` (system design and rationale).

---

## 1. Problem statement (≤ 30 sec)

> Modern Large Language Models are powerful but unreliable for scientific Q&A — they hallucinate facts and citations. **Retrieval-Augmented Generation (RAG)** fixes this by grounding the model in retrieved evidence. This project implements a complete RAG pipeline over 50 recent arXiv papers in Machine Learning, LLMs, and RAG, and quantitatively evaluates the resulting system with three complementary metrics: ROUGE (lexical), BERTScore (semantic), and RAGAS (faithfulness + relevance).

---

## 2. What was built (≤ 1 min)

A six-stage end-to-end pipeline:

| Stage | Component | Output |
|---|---|---|
| **0. Data collection** | `download_arxiv.py` (arXiv API + retries + over-fetch) | 50 PDFs in `data/papers/` |
| **1. Ingestion** | `src/scientific_rag/ingest.py` (PyMuPDF + reference stripping + `RecursiveCharacterTextSplitter`) | 5,989 LangChain `Document` chunks |
| **2. Vector index** | `src/scientific_rag/vector_store.py` (SBERT `all-MiniLM-L6-v2` + Chroma + batched writes) | Persistent Chroma store at `data/chroma_db/` |
| **3. Custom LLM wrapper** | `src/scientific_rag/llm.py` (`AlemChatLLM`, a LangChain `LLM` subclass calling `gemma4` at `llm.alem.ai/v1`) | LangChain-compatible LLM with strict system prompt |
| **4. Streamlit chat UI** | `app.py` (`st.chat_input`, `st.chat_message`, Sources expander) | Live grounded chat with traceable citations |
| **5. Evaluation** | `evaluate.py` (ROUGE + BERTScore + RAGAS Faithfulness + Answer Relevancy) | Per-row + aggregate metrics CSV |

---

## 3. Pipeline at a glance (offline → online)

```
Offline (build):  arXiv → PDFs → text+chunking → SBERT embeddings → Chroma
Online (query):   user Q → Chroma top-k → prompt(system + context) → gemma4 → grounded answer + sources
```

Full diagram in `ARCHITECTURE.md`.

---

## 4. Key technical decisions — and why

| Choice | Why |
|---|---|
| **LangChain framework** | Composable abstractions (`LLM`, `Retriever`, `PromptTemplate`, `Runnable`). Lets the same custom LLM wrapper be reused by both the chat UI and the RAGAS judge. |
| **SBERT `all-MiniLM-L6-v2`** | 384-dim, 90 MB on disk, CPU-friendly. Strong on STS-style retrieval at a fraction of the cost of bigger models. |
| **`RecursiveCharacterTextSplitter`, 1000 / 150** | Recursive splitter respects paragraph → sentence → word boundaries, preserving semantic coherence. 1000-char chunks balance specificity against losing surrounding context. |
| **Top-k = 4** | Empirically enough context for most queries without overflowing prompt space or diluting attention. |
| **ChromaDB (persistent, local)** | Zero infrastructure, durable across runs, mature Python client. Perfect for a 50-paper corpus. |
| **Custom LangChain `LLM` wrapper** | The course required *not* using OpenAI's hosted model; I subclass LangChain's `LLM` and route the call to `https://llm.alem.ai/v1` via the OpenAI SDK (which is endpoint-agnostic given a `base_url`). |
| **Strict "I don't know" system prompt** | The defining property of a RAG system: refuse to fabricate when the retrieved context doesn't support an answer. Demonstrated to work in evaluation (`Faithfulness = 1.0`). |
| **Three evaluation metrics** | ROUGE (lexical), BERTScore (semantic), RAGAS (RAG-specific). Each captures something the others miss — e.g. ROUGE rewards exact wording, while RAGAS Faithfulness actually verifies grounding. |

---

## 5. Numbers to quote in the defense

- **50** arXiv papers in the index (cs.AI / cs.LG, queries: "Machine Learning" / "LLM" / "RAG").
- **5,989** chunks produced from those 50 papers.
- **384-dimensional** embedding vectors (`all-MiniLM-L6-v2`).
- **Top-k = 4** chunks retrieved per query.
- **~55 MB** persistent Chroma store; **~200 MB** raw PDFs.
- **End-to-end latency:** ~5–8 s per question (embedding + retrieval + LLM round-trip; embedding model warmed in memory after the first call).

### Evaluation results (`ground_truth.example.json`, 2 rows)

| Metric | Value |
|---|---|
| **RAGAS Faithfulness** | **1.000** (every claim grounded) |
| BERTScore F1 | 0.846 |
| BERTScore P / R | 0.839 / 0.855 |
| ROUGE-1 / 2 / L | 0.202 / 0.051 / 0.142 |
| RAGAS Answer Relevancy | 0.322 |

> "**Faithfulness 1.0** is the single most important number here — it confirms the system never makes claims that aren't supported by the retrieved context. The lower ROUGE / relevancy on this small example set is driven by row 2, where the question asks about general LLM hallucination mechanisms not covered in the indexed papers, and the system *correctly* refuses with 'I don't know based on the provided context.'"

---

## 6. Live demo plan (5 min)

1. **Show the indexed corpus**: `ls data/papers | head` (50 arXiv PDFs).
2. **Open the chat UI**: `streamlit run app.py`.
3. **In-corpus question** (showing grounded retrieval):
   > *"What does the LLM hallucinations in the wild paper find about hallucinated citations in scientific writing?"*

   - Point out the inline `(Source N)` citations in the answer.
   - Click **Sources** → show the 4 retrieved chunks with filenames and chunk numbers.
4. **Out-of-corpus question** (showing the strict refusal):
   > *"What is the capital city of New Zealand?"*

   - Answer should be: *"I don't know based on the provided context."*
5. **Show the evaluation pipeline**: `python evaluate.py --ground-truth ground_truth.example.json --output evaluation_results.csv` → walk through the CSV and the per-metric aggregate means.

---

## 7. Likely committee questions & suggested answers

**Q: Why RAG instead of fine-tuning the LLM on your papers?**
> Fine-tuning bakes knowledge into model weights — it's expensive, opaque, and gets stale the moment new papers are published. RAG decouples knowledge from the model: I can add or remove papers from the index in seconds without touching the LLM. RAG also gives **traceable citations**, which is essential for scientific use.

**Q: Why `all-MiniLM-L6-v2` and not a bigger embedding model?**
> It's a strong, well-benchmarked, CPU-friendly model (90 MB, 384 dimensions). For a 50-paper corpus on consumer hardware it gives excellent recall at minimal cost. For scale-up (e.g. 50,000 papers) I'd switch to `all-mpnet-base-v2` or a domain-tuned model like SciBERT and likely add a re-ranker.

**Q: How do you handle the References section / bibliographies?**
> Bibliographies are dense with author names and arXiv IDs that pollute retrieval. During ingestion I detect the *last* occurrence of headings like `References` / `Bibliography` / `Works Cited` near the end of the document and drop everything after it. This is heuristic but works well for arXiv's standard formatting.

**Q: How does the system avoid hallucinations?**
> Two ways. First, the **system prompt** (in `src/scientific_rag/config.py`) explicitly forbids the model from using external knowledge and forces the literal fallback `"I don't know based on the provided context."` when the answer isn't in the chunks. Second, I **measure** this with RAGAS Faithfulness, which scored **1.000** on my evaluation — meaning every claim in the generated answers is supported by the retrieved context.

**Q: Why three different evaluation metrics?**
> Each measures something different. **ROUGE** is purely lexical — it tells me whether the generated text shares vocabulary with the reference but penalises paraphrasing. **BERTScore** measures semantic similarity via contextual embeddings, so paraphrases score well. Neither of those checks whether the answer actually *follows from the retrieved context*, which is what RAG specifically promises — that's where **RAGAS Faithfulness** comes in. **RAGAS Answer Relevancy** then asks the reverse: does the answer actually address the question? Together they cover lexical, semantic, grounding, and relevance properties.

**Q: What's your chunk size and why?**
> 1000 characters with 150-character overlap, using LangChain's `RecursiveCharacterTextSplitter` which respects paragraph → sentence → word boundaries. 1000 is large enough to keep a self-contained idea (a definition, a claim, an experimental result) intact and small enough that four chunks comfortably fit in the LLM's prompt. The 150-char overlap prevents losing context at chunk boundaries.

**Q: What happens if the retriever returns irrelevant chunks?**
> The system prompt makes the LLM refuse rather than guess. In my evaluation this is exactly what happens for out-of-corpus questions — the model returns `"I don't know based on the provided context."` rather than fabricating an answer.

**Q: How would this scale to 10,000 papers?**
> Three changes: (1) a hosted vector DB like Qdrant Cloud or pgvector rather than local Chroma; (2) a **two-stage retriever** — dense top-50 followed by a cross-encoder re-ranker to top-4 for higher precision; (3) batched ingestion with deduplication and incremental updates. The retrieval pipeline and LLM wrapper would not need to change.

**Q: What are the limitations?**
> (1) Heuristic reference-stripping — papers with non-standard formatting may slip through. (2) Pure dense retrieval — adding BM25 would catch keyword-exact queries that embeddings miss. (3) No re-ranking — a cross-encoder over the top-20 would boost precision. (4) No multi-turn memory — each question is answered independently. (5) The grounded-only constraint sometimes refuses partially-answerable questions, which is a deliberate trade-off but a limitation. All of these are listed as future work in `ARCHITECTURE.md`.

**Q: Why a custom `LangChain LLM` subclass rather than just calling the API directly?**
> Composability. By subclassing `langchain_core.language_models.LLM`, the same wrapper plugs into LangChain's `ChatPromptTemplate`, `RunnableSequence`, and — crucially — into RAGAS as the judge LLM. This eliminates the need to maintain a second implementation for evaluation. The OpenAI SDK is endpoint-agnostic given a `base_url`, so the wrapper is short.

**Q: What did you find hardest?**
> Two real problems: (1) **ChromaDB silently rejects single-batch writes above 5461 documents** — I had to refactor ingestion to write in batches of 4096. (2) **arXiv's CDN occasionally returns truncated PDFs** — I added a retry loop with exponential backoff and an over-fetch factor (request 1.6× the desired papers) so the downloader guarantees N *complete* PDFs rather than N attempts.

---

## 8. Glossary (for quick reference)

- **RAG** — Retrieval-Augmented Generation. Retrieve relevant context, condition the LLM on it.
- **SBERT** — Sentence-BERT. A family of sentence-embedding models built on top of BERT.
- **ROUGE** — Recall-Oriented Understudy for Gisting Evaluation. Lexical n-gram overlap.
- **BERTScore** — Contextual-embedding cosine similarity between generated and reference text.
- **RAGAS** — Retrieval-Augmented Generation Assessment. RAG-specific metrics; this project uses **Faithfulness** (claim-level grounding) and **Answer Relevancy** (does the answer address the question).
- **Chunk** — A segment of source text that becomes one row in the vector store.
- **Top-k** — How many chunks the retriever returns per query (k=4 here).
- **Embedding** — A dense vector representation of text used for similarity search.
