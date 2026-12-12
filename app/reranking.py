"""Optional cross-encoder reranking for retrieved passages.

The heavyweight sentence-transformers dependency and model are loaded only when
reranking is first used, keeping the default application lightweight.
"""

from typing import Protocol

from app.store import Hit


class Reranker(Protocol):
    def rerank(self, query: str, hits: list[Hit]) -> list[Hit]:
        """Return the same hits ordered by relevance to the query."""
        ...


class CrossEncoderReranker:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        if self._model is None:
            try:
                from sentence_transformers import CrossEncoder
            except ImportError as exc:
                raise RuntimeError(
                    "Cross-encoder reranking requires the optional dependencies. "
                    "Install them with: python -m pip install -r requirements-reranker.txt"
                ) from exc
            self._model = CrossEncoder(self.model_name)
        return self._model

    def rerank(self, query: str, hits: list[Hit]) -> list[Hit]:
        if len(hits) < 2:
            return hits
        pairs = [(query, hit.text) for hit in hits]
        scores = self._get_model().predict(pairs, show_progress_bar=False)
        ranked = sorted(
            zip(scores, hits, strict=True),
            key=lambda item: float(item[0]),
            reverse=True,
        )
        return [
            Hit(
                document_id=hit.document_id,
                filename=hit.filename,
                position=hit.position,
                text=hit.text,
                score=float(score),
            )
            for score, hit in ranked
        ]
