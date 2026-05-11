# scientific-rag

Retrieval-Augmented Generation (RAG) system for scientific (Machine Learning) papers from arXiv.

The pipeline:

1. **Step 0 — Data collection.** `download_arxiv.py` fetches 50 recent papers from `cs.AI` / `cs.LG` matching *Machine Learning*, *LLM*, or *RAG*.
2. **Step 1 — Ingestion.** `ingest.py` extracts text with PyMuPDF, strips the References section, and splits the documents with `RecursiveCharacterTextSplitter` (chunk size 1000 / overlap 150).
3. **Step 2 — Vector store.** Chunks are embedded with `sentence-transformers/all-MiniLM-L6-v2` and persisted in a local Chroma DB at `./data/chroma_db`.
4. **Step 3 — Custom LLM.** `src/scientific_rag/llm.py` exposes `AlemChatLLM`, a LangChain LLM wrapper around the OpenAI-compatible endpoint at `https://llm.alem.ai/v1` (model `gemma4`). A strict system prompt forces the LLM to answer only from the retrieved context.
5. **Step 4 — Streamlit UI.** `app.py` provides a chat interface (`st.chat_input` + `st.chat_message`) with a "Sources" expander showing the exact retrieved chunks and document names.
6. **Step 5 — Evaluation.** `evaluate.py` reads a `ground_truth.json` file, runs each question through the pipeline, and computes ROUGE-1/2/L, BERTScore, RAGAS Faithfulness, and RAGAS Answer Relevancy. Results are written to a CSV.

## Project layout

```
scientific-rag/
├── app.py                       # Streamlit chat UI (Step 4)
├── download_arxiv.py            # arXiv downloader (Step 0)
├── ingest.py                    # PDF → chunks → Chroma (Steps 1 & 2)
├── evaluate.py                  # ROUGE + BERTScore + RAGAS (Step 5)
├── ground_truth.example.json    # Sample ground-truth format
├── requirements.txt
└── src/scientific_rag/
    ├── config.py                # Paths, models, prompts, env vars
    ├── ingest.py                # PyMuPDF extraction + chunking
    ├── llm.py                   # Custom LangChain LLM wrapper (Step 3)
    ├── rag.py                   # Retriever + prompt + LLM chain
    └── vector_store.py          # Persistent Chroma helpers
```

## Setup

```bash
# Python 3.10+ recommended
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Configure the custom LLM endpoint
cp .env.example .env
# then edit .env and set OPENAI_API_KEY for https://llm.alem.ai/v1
```

Environment variables (see `.env.example`):

| Variable           | Default                                           | Notes                              |
|--------------------|---------------------------------------------------|------------------------------------|
| `OPENAI_API_KEY`   | *(required)*                                      | Key for the custom LLM endpoint    |
| `OPENAI_BASE_URL`  | `https://llm.alem.ai/v1`                          | OpenAI-compatible base URL         |
| `GEMMA_MODEL`      | `gemma4`                                          | Model name passed to the endpoint  |
| `EMBEDDING_MODEL`  | `sentence-transformers/all-MiniLM-L6-v2`          | HF SBERT model used for embeddings |
| `PAPERS_DIR`       | `./data/papers`                                   | Where PDFs live                    |
| `CHROMA_DIR`       | `./data/chroma_db`                                | Persistent vector store directory  |
| `COLLECTION_NAME`  | `scientific_papers`                               | Chroma collection name             |
| `TOP_K`            | `4`                                               | Retriever top-k                    |
| `ARXIV_MAX_RESULTS`| `50`                                              | Number of papers to download       |

## Run the pipeline

```bash
# 1) Download papers
python download_arxiv.py            # ~50 PDFs into data/papers/

# 2) Build the vector store
python ingest.py                    # parses PDFs, fills Chroma at data/chroma_db

# 3) Start the chat UI
streamlit run app.py                # open the URL it prints

# 4) Evaluate against a ground-truth file
python evaluate.py \
    --ground-truth ground_truth.json \
    --output evaluation_results.csv
```

### Ground truth format

`ground_truth.json` is a list of objects, each with `question` and `expected_answer`:

```json
[
  {"question": "What is RAG?", "expected_answer": "Retrieval-augmented generation ..."}
]
```

See `ground_truth.example.json` for a starter file.

## Notes on design

* **Custom LangChain LLM.** `AlemChatLLM` subclasses `langchain_core.language_models.LLM`, so it composes with `Runnable`s, prompt templates, and chains. It speaks the OpenAI Chat Completions schema via the official `openai` Python client pointed at the custom `base_url`.
* **Strict grounding.** `RAG_SYSTEM_PROMPT` in `src/scientific_rag/config.py` instructs the LLM to answer "I don't know based on the provided context." when the retrieved chunks don't contain the answer.
* **Reference-section stripping.** During ingestion we detect a trailing `References` / `Bibliography` heading and drop everything after it to reduce noise in the index.
* **Persistent storage.** Chroma persists at `./data/chroma_db`. Re-running `ingest.py` resets the collection by default; pass `--no-reset` to append instead.
* **Evaluation skip-flags.** `evaluate.py --skip-ragas` / `--skip-bertscore` run subsets of the metrics, useful in environments where the optional models cannot be downloaded.
