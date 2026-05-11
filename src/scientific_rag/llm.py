"""Custom LangChain LLM wrapper around the user's OpenAI-compatible endpoint.

The user's API is OpenAI-compatible (same schema as
`client.chat.completions.create`), but it is **not** OpenAI.  This module
provides:

* :class:`AlemChatLLM` — a :class:`langchain_core.language_models.LLM`
  subclass that calls the endpoint via the official ``openai`` Python
  client.  It plugs directly into any LangChain chain / runnable.
* :func:`call_llm` — a standalone helper that takes a system prompt, a
  user prompt and an optional context string and returns the model's
  string completion.  Useful for evaluation scripts that don't need the
  full LangChain runnable interface.
"""

from __future__ import annotations

from typing import Any, ClassVar, Iterator, List, Optional

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import LLM
from langchain_core.outputs import GenerationChunk
from openai import OpenAI
from pydantic import Field

from . import config


def _make_client(api_key: str | None = None, base_url: str | None = None) -> OpenAI:
    """Build a configured OpenAI client pointing at the custom endpoint."""
    return OpenAI(
        api_key=api_key or config.OPENAI_API_KEY or "missing-api-key",
        base_url=base_url or config.OPENAI_BASE_URL,
    )


class AlemChatLLM(LLM):
    """LangChain LLM that talks to the custom Gemma endpoint at
    ``llm.alem.ai`` (or any other OpenAI-compatible base URL).
    """

    model: str = Field(default_factory=lambda: config.GEMMA_MODEL)
    temperature: float = Field(default_factory=lambda: config.LLM_TEMPERATURE)
    max_tokens: int = Field(default_factory=lambda: config.LLM_MAX_TOKENS)
    api_key: str = Field(default_factory=lambda: config.OPENAI_API_KEY)
    base_url: str = Field(default_factory=lambda: config.OPENAI_BASE_URL)
    system_prompt: Optional[str] = None

    # Class-level config (not a model field)
    _supports_streaming: ClassVar[bool] = True

    @property
    def _llm_type(self) -> str:
        return "alem-chat"

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "base_url": self.base_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

    def _build_messages(self, prompt: str) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        client = _make_client(self.api_key, self.base_url)
        resp = client.chat.completions.create(
            model=self.model,
            messages=self._build_messages(prompt),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stop=stop,
        )
        return resp.choices[0].message.content or ""

    def _stream(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[GenerationChunk]:
        client = _make_client(self.api_key, self.base_url)
        stream = client.chat.completions.create(
            model=self.model,
            messages=self._build_messages(prompt),
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stop=stop,
            stream=True,
        )
        for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            token = getattr(delta, "content", None) or ""
            if not token:
                continue
            gen_chunk = GenerationChunk(text=token)
            if run_manager is not None:
                run_manager.on_llm_new_token(token, chunk=gen_chunk)
            yield gen_chunk


def call_llm(
    prompt: str,
    *,
    system_prompt: Optional[str] = None,
    context: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
) -> str:
    """Standalone helper that mirrors the snippet in the project brief.

    If ``context`` is supplied it is prepended to the user prompt under a
    clearly labelled section so the model knows what to ground on.
    """
    client = _make_client()
    user_content = prompt
    if context:
        user_content = (
            "Use the following context to answer the question.\n\n"
            f"<context>\n{context}\n</context>\n\n"
            f"Question: {prompt}"
        )

    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_content})

    resp = client.chat.completions.create(
        model=model or config.GEMMA_MODEL,
        messages=messages,
        temperature=config.LLM_TEMPERATURE if temperature is None else temperature,
        max_tokens=config.LLM_MAX_TOKENS if max_tokens is None else max_tokens,
    )
    return resp.choices[0].message.content or ""
