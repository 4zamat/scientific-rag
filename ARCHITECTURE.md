# Architecture

This document explains the **system design**, **data flow**, and **design rationale** behind `scientific-rag`. Read this alongside the inline code comments and `DEFENSE.md`.

---

## High-level pipeline

```
                    ┌────────────────────────────────────────────────────────┐
                    │                   OFFLINE (build-time)                 │
                    └────────────────────────────────────────────────────────┘

  arXiv API ──► download_arxiv.py ──► data/papers/*.pdf
                                              │
                                              ▼
                            src/scientific_rag/ingest.py
                            (PyMuPDF text extraction
                             + References stripping
                             + RecursiveCharacterTextSplitter
                                chunk_size=1000, overlap=150)
                                              │
                                              ▼
                              5,989 LangChain Documents
                                              │
                                              ▼
                       src/scientific_rag/vector_store.py
                         (SBERT all-MiniLM-L6-v2 embeddings
                          → batched writes of 4096 docs)
                                              │
                                              ▼
                              data/chroma_db (persistent)

                    ┌────────────────────────────────────────────────────────┐
                    │                   ONLINE (query-time)                  │
                    └────────────────────────────────────────────────────────┘

  User question ──► Streamlit (app.py) ──► RAGPipeline.invoke()
                                                  │
                                                  ▼
                                     Chroma retriever (top_k=4)
                                                  │
                              ┌───────────────────┼───────────────────┐
                              ▼                                       ▼
                  4 retrieved chunks                    PromptTemplate (system + human)
                  with metadata                                       │
                              │                                       ▼
                              └─────► format_docs() ────► AlemChatLLM.invoke()
                                                  │           (gemma4 @ llm.alem.ai/v1)
                                                  ▼
                                            grounded answer
                                                  │
                                                  ▼
                                  st.chat_message + st.expander("Sources")
```

---

## Components

### `download_arxiv.py` — Step 0
- Uses the `arxiv` Python client to search `(cat:cs.AI OR cat:cs.LG) AND (abs:"Machine Learning" OR abs:"LLM" OR abs:"RAG")` sorted by submission date descending.
- **Over-fetches** by a factor of 1.6× (e.g. 80 candidates for 50 desired papers) to absorb arXiv CDN failures.
- Retries each download up to **3 times** with exponential backoff, and deletes empty / partial PDFs between retries.
- Final guarantee: **N complete PDFs** (default 50), not "N attempted downloads".

### `src/scientific_rag/ingest.py` — Step 1
- `extract_text_from_pdf` uses **PyMuPDF (`fitz`)** to extract per-page text and concatenates pages.
- Reference-stripping: a regex (`_REFERENCES_PATTERN`) finds the *last* occurrence of headings like `References`, `Bibliography`, or `Works Cited` near the end of the document and drops everything after it. This significantly reduces noise — bibliographies are dense with author names and arXiv IDs that pollute retrieval.
- Chunking: `RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)`. Recursive splitting prefers paragraph → sentence → word boundaries, preserving semantic coherence better than fixed-window splits.
- Each chunk becomes a `langchain_core.documents.Document` with metadata `{source: filename, chunk_index, chunk_count}`. The metadata flows through retrieval to the UI's Sources expander.

### `src/scientific_rag/vector_store.py` — Step 2
- Embedding model: `sentence-transformers/all-MiniLM-L6-v2` via `langchain_huggingface.HuggingFaceEmbeddings`. 384-dimensional vectors, ~90 MB on disk, runs CPU-only at acceptable speed.
- Persistence: **ChromaDB** with `persist_directory=./data/chroma_db`, collection `scientific_papers`. The DB persists across runs, so you only ingest once.
- **Batched writes** (`_CHROMA_BATCH_SIZE = 4096`): Chroma's SQLite backend caps single-batch `add` operations at ~5461 documents. We write in 4096-doc batches to stay safely under that ceiling.
- `reset=True` (default for `ingest.py`) deletes any existing collection before re-indexing.

### `src/scientific_rag/llm.py` — Step 3
- `AlemChatLLM` extends `langchain_core.language_models.LLM` so it plugs into LangChain's `Runnable` ecosystem (chains, prompts, output parsers).
- Internally calls `openai.OpenAI(api_key=..., base_url="https://llm.alem.ai/v1").chat.completions.create(model="gemma4", messages=...)`. The OpenAI SDK is endpoint-agnostic as long as the server implements the Chat Completions schema.
- Supports `_stream` for token-by-token responses (used implicitly by LangChain when streaming is enabled).
- A standalone `call_llm(prompt, context=...)` helper is also exposed for non-LangChain usage that mirrors the user's original API snippet.

### `src/scientific_rag/rag.py` — RAG orchestration
- `build_rag_chain(top_k=4)` returns a `RAGPipeline` wrapping:
  - **retriever** = Chroma `as_retriever(search_kwargs={"k": 4})`
  - **prompt** = `ChatPromptTemplate` with system message (`RAG_SYSTEM_PROMPT`) and human message containing the formatted context + question
  - **LLM** = `AlemChatLLM`
- `RAGPipeline.invoke(question)` returns a `RAGResult` with `.answer` (str) and `.source_documents` (list of LangChain `Document`s with metadata).
- `format_docs(docs)` renders chunks as `[Source 1 | filename]\n<text>` blocks so the LLM can reference them inline by number.

### System prompt — strict grounding
The system prompt in `src/scientific_rag/config.py` does three things:
1. **Forbids external knowledge**: the model may only use the provided context.
2. **Forces a fallback**: if the context doesn't cover the question, reply *"I don't know based on the provided context."* verbatim.
3. **Encourages citation**: when answering, refer to chunks by `(Source N)` so the user can trace claims to chunks.

This is what makes the system *actually* RAG (i.e. grounded), as opposed to just an LLM that occasionally happens to mention retrieved text.

### `app.py` — Streamlit UI (Step 4)
- `@st.cache_resource` caches the `RAGPipeline` so the SBERT model + Chroma client are loaded once per session.
- Sidebar shows model / endpoint / embedding / collection / top-k — useful for live demos.
- Per-message **Sources expander** shows each retrieved chunk's `source` filename, `chunk_index`, and the chunk text.
- Conversation state lives in `st.session_state`; a **Clear conversation** button resets it.

### `evaluate.py` — Step 5
- Reads `ground_truth.json` (list of `{question, expected_answer}` objects).
- Runs each question through the pipeline and computes:
  - **ROUGE-1 / ROUGE-2 / ROUGE-L** via `rouge_score` (lexical n-gram overlap).
  - **BERTScore P / R / F1** via `bert_score` (contextual-embedding cosine similarity using `roberta-large` by default).
  - **RAGAS Faithfulness** — fraction of generated claims supported by the retrieved context. Uses `AlemChatLLM` as judge LLM and `all-MiniLM-L6-v2` as judge embeddings.
  - **RAGAS Answer Relevancy** — semantic relevance of the answer to the question, computed via reverse-question generation.
- Writes per-row scores + aggregate means to a CSV.
- `--skip-ragas` / `--skip-bertscore` flags let you turn off the heavier metrics during iteration.

---

## Key design decisions and trade-offs

| Decision | Rationale | Trade-off |
|---|---|---|
| **SBERT `all-MiniLM-L6-v2` for embeddings** | Lightweight (90 MB), CPU-friendly, well-benchmarked on STS-style tasks. | Lower ceiling vs. larger models like `all-mpnet-base-v2` (~3× larger, ~5% better on benchmarks). Acceptable for a 50-paper corpus. |
| **Chunk size 1000, overlap 150** | Matches the brief and is a common default for scientific text — large enough to keep an idea coherent, small enough that 4 chunks comfortably fit in the LLM context. | Smaller chunks would improve retrieval recall but risk fragmenting equations / definitions. |
| **`top_k = 4`** | Empirically enough context for most questions without overflowing the LLM's prompt or diluting attention. | Some multi-paper synthesis questions may need a larger k or a re-ranker. |
| **ChromaDB on disk (single-node)** | Zero infrastructure, fully local, persistent across runs. | Doesn't scale beyond a single machine; for ≫50 papers you'd want a hosted vector DB. |
| **Custom LangChain `LLM` wrapper (vs. raw `openai` calls)** | Composability with LangChain prompts/chains; consistent interface for the RAG chain and the RAGAS judge. | Slightly more boilerplate than a standalone function. The standalone `call_llm` helper is also exposed in case it's needed. |
| **References stripping via regex** | Reduces dense bibliography noise that otherwise dominates retrieval. | Heuristic — a paper with non-standard reference headings may not be stripped (no functional issue, just slightly noisier retrieval). |
| **Over-fetch + retry on arXiv** | arXiv's CDN occasionally serves truncated PDFs; the downloader is responsible for guaranteeing N complete PDFs. | Slight runtime overhead (1.6× candidates, up to 3 retries each) — well worth it for reproducibility. |
| **`reset=True` default for ingestion** | Re-ingestion is idempotent; previous runs don't leak stale chunks if you change the chunk size or strip rules. | If you build a multi-source index, you'd want incremental ingestion instead. |
| **Strict "I don't know" fallback** | Prevents hallucination, demonstrates grounding works. | Sometimes refuses questions that *could* be partially answered — a trade-off worth making for a grounded RAG system. |

---

## Observed evaluation results (`ground_truth.example.json`, 2 rows)

| Metric | Value | Reading |
|---|---|---|
| RAGAS **Faithfulness** | **1.000** | Every generated claim is supported by the retrieved context — zero hallucinations. |
| BERTScore F1 | 0.846 | Strong semantic overlap with reference answers. |
| ROUGE-1 | 0.202 | Low because the model's wording differs from the textbook reference; expected for grounded generation. |
| RAGAS Answer Relevancy | 0.322 | Pulled down by the out-of-corpus row where the model correctly refused. |

In practice, swap `ground_truth.example.json` for paper-specific questions and these scores rise substantially.

---

## What this design does *not* do (out of scope, future work)

- **Hybrid retrieval** (BM25 + dense). Pure dense retrieval is good for these papers; for noisier corpora a hybrid setup would help.
- **Re-ranking** (e.g. cross-encoder over the top-k). A cross-encoder over top-20 → top-4 would likely boost retrieval precision noticeably.
- **Per-document filtering** (e.g. "ask only paper X"). The current retriever runs across the whole collection.
- **Multi-turn conversational memory.** The system answers each question independently; there's no follow-up context tracking.
- **Streaming UI.** `AlemChatLLM._stream` supports streaming, but the Streamlit UI calls `invoke` in batch mode for simplicity.
- **Distributed / hosted vector DB.** ChromaDB local store is fine for 50 papers; scale-out would require a different backend.
