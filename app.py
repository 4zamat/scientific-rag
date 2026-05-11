"""Step 4 — Streamlit chat UI for the scientific-paper RAG system."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Make ``src/`` importable when running as a streamlit script.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from scientific_rag import config  # noqa: E402
from scientific_rag.rag import build_rag_chain  # noqa: E402


st.set_page_config(
    page_title="Scientific RAG",
    page_icon=":microscope:",
    layout="wide",
)


@st.cache_resource(show_spinner="Loading retriever and LLM ...")
def _get_pipeline():
    return build_rag_chain(top_k=config.TOP_K)


def _render_sources(docs) -> None:
    if not docs:
        st.write("_No sources retrieved._")
        return
    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", "unknown")
        chunk_idx = doc.metadata.get("chunk_index", "?")
        with st.container(border=True):
            st.markdown(f"**Source {i}** — `{source}` (chunk {chunk_idx})")
            st.write(doc.page_content)


def main() -> None:
    st.title("Scientific Paper RAG")
    st.caption(
        "Ask questions about the indexed arXiv papers. Answers are grounded "
        "only in the retrieved context."
    )

    with st.sidebar:
        st.header("Configuration")
        st.write(f"**Model:** `{config.GEMMA_MODEL}`")
        st.write(f"**Endpoint:** `{config.OPENAI_BASE_URL}`")
        st.write(f"**Embeddings:** `{config.EMBEDDING_MODEL}`")
        st.write(f"**Collection:** `{config.COLLECTION_NAME}`")
        st.write(f"**Top-K:** `{config.TOP_K}`")
        if st.button("Clear conversation"):
            st.session_state.pop("messages", None)
            st.rerun()

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Replay history.
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and msg.get("sources"):
                with st.expander("Sources"):
                    _render_sources(msg["sources"])

    question = st.chat_input("Ask a question about the indexed papers...")
    if not question:
        return

    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    pipeline = _get_pipeline()
    with st.chat_message("assistant"):
        with st.spinner("Retrieving and generating..."):
            try:
                result = pipeline.invoke(question)
            except Exception as exc:  # noqa: BLE001
                st.error(f"Pipeline error: {exc}")
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": f"_Error: {exc}_",
                        "sources": [],
                    }
                )
                return
        st.markdown(result.answer)
        with st.expander("Sources"):
            _render_sources(result.source_documents)

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result.answer,
            "sources": result.source_documents,
        }
    )


if __name__ == "__main__":
    main()
