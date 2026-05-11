# scientific-rag

A complete **Retrieval-Augmented Generation (RAG)** system for scientific (Machine Learning) papers from arXiv, built with LangChain, ChromaDB, Sentence-Transformers, Streamlit, and a custom Gemma LLM endpoint.

> 📚 Additional documentation: see [`ARCHITECTURE.md`](./ARCHITECTURE.md) for the system design and [`DEFENSE.md`](./DEFENSE.md) for a thesis-defense brief (problem framing, design rationale, evaluation results, likely committee questions).

---

## What it does

1. **Step 0 — Data collection.** `download_arxiv.py` fetches 50 recent papers from `cs.AI` / `cs.LG` matching *Machine Learning*, *LLM*, or *RAG*.
2. **Step 1 — Ingestion.** `ingest.py` extracts text with PyMuPDF, strips the References section, and splits each document with `RecursiveCharacterTextSplitter` (chunk size 1000, overlap 150).
3. **Step 2 — Vector store.** Chunks are embedded with `sentence-transformers/all-MiniLM-L6-v2` and persisted in a local Chroma DB at `./data/chroma_db`.
4. **Step 3 — Custom LLM.** `src/scientific_rag/llm.py` exposes `AlemChatLLM`, a LangChain LLM wrapper around the OpenAI-compatible endpoint at `https://llm.alem.ai/v1` (model `gemma4`). A strict system prompt forces the LLM to answer only from the retrieved context, falling back to *"I don't know based on the provided context."* when the answer is not in the retrieved chunks.
5. **Step 4 — Streamlit UI.** `app.py` provides a chat interface (`st.chat_input` + `st.chat_message`) with a **Sources** expander showing the exact retrieved chunks and document names.
6. **Step 5 — Evaluation.** `evaluate.py` reads a `ground_truth.json` file, runs each question through the pipeline, and computes **ROUGE-1/2/L**, **BERTScore**, **RAGAS Faithfulness**, and **RAGAS Answer Relevancy**. Results are written to a CSV.

---

## Project layout

```
scientific-rag/
├── app.py                       # Streamlit chat UI (Step 4)
├── download_arxiv.py            # arXiv downloader (Step 0)
├── ingest.py                    # PDF → chunks → Chroma (Steps 1 & 2)
├── evaluate.py                  # ROUGE + BERTScore + RAGAS (Step 5)
├── ground_truth.example.json    # Sample ground-truth format
├── requirements.txt
├── .env.example                 # Template for environment variables
├── ARCHITECTURE.md              # System design + component diagram
├── DEFENSE.md                   # Talking points for thesis defense
└── src/scientific_rag/
    ├── config.py                # Paths, models, prompts, env vars
    ├── ingest.py                # PyMuPDF extraction + chunking
    ├── llm.py                   # Custom LangChain LLM wrapper (Step 3)
    ├── rag.py                   # Retriever + prompt + LLM chain
    └── vector_store.py          # Persistent Chroma helpers
```

---

## Prerequisites

- **Python 3.10 or newer** (`python --version` to check)
- **~3 GB free disk** (50 PDFs ≈ 200 MB, Chroma index ≈ 55 MB, model caches ≈ 2 GB on first run)
- **Stable internet** for the initial arXiv download, the HuggingFace model download, and live calls to `https://llm.alem.ai/v1`
- An **API key** for `https://llm.alem.ai/v1` (this is the key you used during this project — it's *not* an OpenAI key, even though the variable is named `OPENAI_API_KEY` for SDK compatibility)

---

## Setup

### 1. Clone

```bash
git clone https://github.com/4zamat/scientific-rag.git
cd scientific-rag
```

### 2. Create a virtual environment and install dependencies

**Linux / macOS:**

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> First-time install downloads PyTorch + Transformers; expect **~5–10 min** and ~2 GB of packages.

### 3. Configure environment variables

```bash
cp .env.example .env       # Linux/macOS
# or on Windows PowerShell:
Copy-Item .env.example .env
```

Open `.env` and set **at minimum** the API key:

```ini
# Your key for https://llm.alem.ai/v1 (this is NOT an OpenAI key —
# the variable is named OPENAI_API_KEY because the openai SDK reads it).
OPENAI_API_KEY=your_alem_api_key_here

# Leave the rest at their defaults unless you have a reason to change them.
OPENAI_BASE_URL=https://llm.alem.ai/v1
GEMMA_MODEL=gemma4
```

Full list of environment variables (all have defaults except `OPENAI_API_KEY`):

| Variable           | Default                                           | Notes                              |
|--------------------|---------------------------------------------------|------------------------------------|
| `OPENAI_API_KEY`   | *(required)*                                      | Your key for the Alem LLM endpoint |
| `OPENAI_BASE_URL`  | `https://llm.alem.ai/v1`                          | OpenAI-compatible base URL         |
| `GEMMA_MODEL`      | `gemma4`                                          | Model name passed to the endpoint  |
| `EMBEDDING_MODEL`  | `sentence-transformers/all-MiniLM-L6-v2`          | HF SBERT model used for embeddings |
| `PAPERS_DIR`       | `./data/papers`                                   | Where PDFs live                    |
| `CHROMA_DIR`       | `./data/chroma_db`                                | Persistent vector store directory  |
| `COLLECTION_NAME`  | `scientific_papers`                               | Chroma collection name             |
| `TOP_K`            | `4`                                               | Retriever top-k                    |
| `ARXIV_MAX_RESULTS`| `50`                                              | Number of papers to download       |

---

## Run the pipeline

Run the four commands below **in order** the first time. Steps 1 and 2 only need to be run once — after that, the Chroma index persists on disk and you can jump straight to `streamlit run app.py`.

```bash
# 1) Download papers — ~3–5 min, ~200 MB
python download_arxiv.py

# 2) Build the vector store — ~3–5 min (first run downloads SBERT model ~90 MB)
python ingest.py

# 3) Start the chat UI — opens at http://localhost:8501
streamlit run app.py

# 4) Run automated evaluation against a ground-truth file
python evaluate.py \
    --ground-truth ground_truth.json \
    --output evaluation_results.csv
```

### What you should see

After step 1: 50 PDFs in `data/papers/`.

After step 2: log lines like

```
Produced 5989 chunks total
Indexed batch 0-4096 / 5989
Indexed batch 4096-5989 / 5989
Done. Collection 'scientific_papers' ready.
```

After step 3: a browser tab at `http://localhost:8501` showing the **Scientific Paper RAG** chat. Ask a question (e.g. *"What does the LLM hallucinations in the wild paper find about hallucinated citations?"*) — the assistant replies with citations like *(Source 2)*, and clicking **Sources** reveals the exact retrieved chunks with file names and chunk indices.

After step 4: a CSV with 12 columns including `rouge1`, `bertscore_f1`, `faithfulness`, `answer_relevancy`, and the per-row generated answers. Aggregate means are logged to the console.

### Ground-truth format

`ground_truth.json` is a list of objects, each with `question` and `expected_answer`:

```json
[
  {"question": "What is RAG?", "expected_answer": "Retrieval-augmented generation ..."}
]
```

See `ground_truth.example.json` for a starter file. For a fair evaluation, the questions should be answerable *from the indexed papers* — otherwise the strict system prompt will (correctly) return *"I don't know based on the provided context."*

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ModuleNotFoundError: No module named 'scientific_rag'` when running scripts | Activate the venv (`source .venv/bin/activate` / `Activate.ps1`); the scripts add `src/` to `sys.path` automatically. |
| `arxiv.UnexpectedEmptyPageError` or partial PDF downloads during step 1 | arXiv's CDN is occasionally flaky. The downloader already retries 3× per paper; just re-run `python download_arxiv.py` to fill any gaps. |
| `chromadb.errors.InternalError: ValueError: Batch size of N is greater than max batch size of 5461` | Ingestion already batches at 4096; if you customised the chunk size and hit this, lower `_CHROMA_BATCH_SIZE` in `src/scientific_rag/vector_store.py`. |
| `RuntimeError: ... no GPU available` when loading SBERT | Harmless — the embedding model runs on CPU by default. |
| Chat replies *"I don't know based on the provided context."* to every question | (a) Verify `data/chroma_db/` exists and contains files; re-run `python ingest.py` if not. (b) Your question may be out-of-corpus — try a paper-specific query. |
| `AuthenticationError` or `401` from the LLM | Check `OPENAI_API_KEY` in `.env` — it must be your Alem key, not an OpenAI key. |
| Streamlit cache stale after a new ingestion run | Click **Clear conversation** or restart Streamlit (`Ctrl+C`, then `streamlit run app.py`). |

---

## Notes on design

* **Custom LangChain LLM.** `AlemChatLLM` subclasses `langchain_core.language_models.LLM`, so it composes with `Runnable`s, prompt templates, and chains. It speaks the OpenAI Chat Completions schema via the official `openai` Python client pointed at the custom `base_url`. This is why the env var is called `OPENAI_API_KEY` — the SDK reads that name regardless of which endpoint you actually call.
* **Strict grounding.** `RAG_SYSTEM_PROMPT` in `src/scientific_rag/config.py` instructs the LLM to answer *"I don't know based on the provided context."* when the retrieved chunks don't contain the answer.
* **Reference-section stripping.** During ingestion we detect a trailing `References` / `Bibliography` heading and drop everything after it to reduce noise in the index.
* **Batched Chroma writes.** Chroma's default backend caps single-batch adds at ~5461 documents; ingestion writes in batches of 4096 to stay safely under that limit.

For the full architectural rationale, see [`ARCHITECTURE.md`](./ARCHITECTURE.md).
