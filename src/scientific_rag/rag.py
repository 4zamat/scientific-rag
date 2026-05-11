"""RAG pipeline wiring the retriever, prompt and custom LLM together."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda, RunnablePassthrough

from . import config
from .llm import AlemChatLLM
from .vector_store import get_vector_store


@dataclass
class RAGResult:
    """The full payload returned by :meth:`RAGPipeline.invoke`."""

    question: str
    answer: str
    source_documents: list[Document]

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "answer": self.answer,
            "contexts": [d.page_content for d in self.source_documents],
            "sources": [d.metadata.get("source", "?") for d in self.source_documents],
        }


def format_docs(docs: list[Document]) -> str:
    """Render retrieved chunks as a numbered, source-tagged block."""
    blocks: list[str] = []
    for i, doc in enumerate(docs, start=1):
        source = doc.metadata.get("source", "unknown")
        blocks.append(f"[Source {i} | {source}]\n{doc.page_content.strip()}")
    return "\n\n".join(blocks)


def _build_prompt() -> ChatPromptTemplate:
    return ChatPromptTemplate.from_messages(
        [
            ("system", config.RAG_SYSTEM_PROMPT),
            (
                "human",
                "Context:\n{context}\n\n"
                "Question: {question}\n\n"
                "Answer the question using only the context above.",
            ),
        ]
    )


class RAGPipeline:
    """Thin wrapper that exposes both retrieval and final answer."""

    def __init__(
        self,
        *,
        top_k: int = config.TOP_K,
        llm: AlemChatLLM | None = None,
    ) -> None:
        self.top_k = top_k
        self.vector_store = get_vector_store()
        self.retriever = self.vector_store.as_retriever(search_kwargs={"k": top_k})
        self.llm: AlemChatLLM = llm or AlemChatLLM()
        self.prompt = _build_prompt()
        self._chain: Runnable = (
            {
                "context": RunnableLambda(lambda x: format_docs(x["documents"])),
                "question": RunnableLambda(lambda x: x["question"]),
            }
            | self.prompt
            | self.llm
            | StrOutputParser()
        )

    def retrieve(self, question: str) -> list[Document]:
        return self.retriever.invoke(question)

    def answer(self, question: str, docs: list[Document]) -> str:
        return self._chain.invoke({"documents": docs, "question": question})

    def invoke(self, question: str) -> RAGResult:
        docs = self.retrieve(question)
        answer = self.answer(question, docs)
        return RAGResult(question=question, answer=answer, source_documents=docs)


def build_rag_chain(top_k: int = config.TOP_K) -> RAGPipeline:
    """Factory used by ``app.py`` and ``evaluate.py``."""
    return RAGPipeline(top_k=top_k)


__all__ = [
    "RAGPipeline",
    "RAGResult",
    "build_rag_chain",
    "format_docs",
]


# Re-export so consumers can use the passthrough if they roll their own chain.
_ = RunnablePassthrough  # keep import for downstream type-checking ergonomics
