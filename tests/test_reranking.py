import numpy as np

from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import ExtractiveGenerator
from app.reranking import CrossEncoderReranker
from app.service import RagService
from app.store import Hit, Store


class FakeReranker:
    def __init__(self):
        self.called_with = None

    def rerank(self, query, hits):
        self.called_with = (query, hits)
        return list(reversed(hits))


def test_cross_encoder_reranker_sorts_by_model_score():
    class FakeModel:
        def predict(self, pairs, show_progress_bar=False):
            assert show_progress_bar is False
            return np.array([0.1, 0.9])

    reranker = CrossEncoderReranker("fake-model")
    reranker._model = FakeModel()
    hits = [
        Hit(1, "a.txt", 0, "less relevant", 0.5),
        Hit(2, "b.txt", 0, "more relevant", 0.4),
    ]

    results = reranker.rerank("question", hits)

    assert [hit.text for hit in results] == ["more relevant", "less relevant"]
    assert results[0].score == 0.9


def test_cross_encoder_reranker_does_not_load_model_for_zero_or_one_hit():
    reranker = CrossEncoderReranker("fake-model")
    hit = Hit(1, "a.txt", 0, "only passage", 0.5)

    assert reranker.rerank("question", []) == []
    assert reranker.rerank("question", [hit]) == [hit]
    assert reranker._model is None


def test_service_uses_candidate_pool_then_returns_requested_k(tmp_path):
    settings = Settings(data_dir=tmp_path, top_k=2, reranker_candidates=3)
    store = Store(tmp_path / "db.sqlite3")
    embedder = HashingEmbedder()
    passages = ["alpha policy", "beta policy", "gamma policy"]
    vectors = embedder.embed(passages)
    store.add_document("policy.txt", passages, vectors, embedder.name)
    reranker = FakeReranker()
    service = RagService(
        settings, store, embedder, ExtractiveGenerator(), reranker=reranker
    )

    results = service.retrieve("policy", 2)

    assert len(reranker.called_with[1]) == 3
    assert len(results) == 2
    assert results[0].text == "gamma policy"


def test_default_settings_leave_reranking_disabled():
    settings = Settings()
    assert settings.reranker_provider == "none"
