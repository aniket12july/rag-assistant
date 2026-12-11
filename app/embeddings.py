import re
import zlib
from typing import Protocol

import numpy as np

from app.config import Settings

_STOPWORDS = frozenset(
    "a an and are as at be by can do does for from has have how i if in is it its of on or "
    "that the their there this to was we what when where which who will with you your".split()
)


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> np.ndarray:
        """Return an (n, d) float32 array of L2-normalised vectors."""
        ...


class HashingEmbedder:
    """Dependency-free bag-of-words embedder (hashed unigrams and bigrams).

    It needs no network or API key, so the app and its tests run offline.
    It matches on shared words, not meaning. Use OpenAIEmbedder for semantic search.
    """

    def __init__(self, dim: int = 2048) -> None:
        self.dim = dim
        self.name = f"local-hashing-{dim}"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            tokens = [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS]
            features = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:], strict=False)]
            for feature in features:
                out[row, zlib.crc32(feature.encode()) % self.dim] += 1.0
        np.log1p(out, out=out)
        return _normalise(out)


class OpenAIEmbedder:
    def __init__(self, model: str, batch_size: int = 64) -> None:
        from openai import OpenAI

        self._client = OpenAI()
        self._model = model
        self._batch_size = batch_size
        self.name = f"openai-{model}"

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self._batch_size):
            batch = texts[i : i + self._batch_size]
            response = self._client.embeddings.create(model=self._model, input=batch)
            vectors.extend(item.embedding for item in response.data)
        return _normalise(np.asarray(vectors, dtype=np.float32))


def _normalise(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


def get_embedder(settings: Settings) -> Embedder:
    if settings.embedding_provider == "openai":
        return OpenAIEmbedder(settings.embedding_model)
    return HashingEmbedder()
