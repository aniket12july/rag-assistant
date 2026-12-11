from typing import Protocol

from app.config import Settings
from app.store import Hit

SYSTEM_PROMPT = (
    "You answer questions using only the numbered context passages provided. "
    "If the passages do not contain the answer, say that you could not find it in the "
    "documents. Do not use outside knowledge. Cite the passages you used like [1] or [2]."
)


def build_user_message(question: str, passages: list[Hit]) -> str:
    context = "\n\n".join(f"[{i}] ({p.filename})\n{p.text}" for i, p in enumerate(passages, 1))
    return f"Context:\n{context}\n\nQuestion: {question}"


class Generator(Protocol):
    def answer(self, question: str, passages: list[Hit]) -> str: ...


class ExtractiveGenerator:
    """No-LLM fallback: returns the best-matching passage as the answer."""

    def answer(self, question: str, passages: list[Hit]) -> str:
        best = passages[0]
        return f"Most relevant passage ({best.filename}):\n\n{best.text}"


class OpenAIGenerator:
    def __init__(self, model: str) -> None:
        from openai import OpenAI

        self._client = OpenAI()
        self._model = model

    def answer(self, question: str, passages: list[Hit]) -> str:
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_message(question, passages)},
            ],
        )
        return response.choices[0].message.content or ""


class AnthropicGenerator:
    def __init__(self, model: str) -> None:
        from anthropic import Anthropic

        self._client = Anthropic()
        self._model = model

    def answer(self, question: str, passages: list[Hit]) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": build_user_message(question, passages)}],
        )
        return "".join(block.text for block in response.content if block.type == "text")


def get_generator(settings: Settings) -> Generator:
    if settings.llm_provider == "openai":
        return OpenAIGenerator(settings.llm_model)
    if settings.llm_provider == "anthropic":
        return AnthropicGenerator(settings.llm_model)
    return ExtractiveGenerator()
