import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import ExtractiveGenerator
from app.main import create_app
from app.service import RagService
from app.store import Store


class RecordingGenerator:
    def __init__(self) -> None:
        self.calls: list[tuple[str, list]] = []

    def answer(self, question, passages):
        self.calls.append((question, passages))
        return "generated answer"


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path)


@pytest.fixture
def make_client(tmp_path):
    def _make(generator=None, **overrides):
        cfg = Settings(data_dir=tmp_path, **overrides)
        service = RagService(
            cfg,
            Store(tmp_path / "test.sqlite3"),
            HashingEmbedder(),
            generator or ExtractiveGenerator(),
        )
        return TestClient(create_app(cfg, service))

    return _make
