import sqlite3

from app.config import Settings
from app.embeddings import HashingEmbedder
from app.llm import ExtractiveGenerator
from app.service import RagService
from app.store import Store

TEXT = b"Passwords must be at least 14 characters long."


def make_service(tmp_path, embedder, **settings):
    cfg = Settings(data_dir=tmp_path, **settings)
    return RagService(cfg, Store(tmp_path / "db.sqlite3"), embedder, ExtractiveGenerator())


def test_changing_the_embedder_allows_reindexing(tmp_path):
    first = make_service(tmp_path, HashingEmbedder(dim=2048))
    assert first.ingest("a.txt", TEXT)["duplicate"] is False
    second = make_service(tmp_path, HashingEmbedder(dim=512))
    assert second.ingest("a.txt", TEXT)["duplicate"] is False
    assert second.ingest("a.txt", TEXT)["duplicate"] is True


def test_changing_chunk_settings_allows_reindexing(tmp_path):
    service = make_service(tmp_path, HashingEmbedder())
    assert service.ingest("a.txt", TEXT)["duplicate"] is False
    other = make_service(tmp_path, HashingEmbedder(), chunk_size=300, chunk_overlap=50)
    assert other.ingest("a.txt", TEXT)["duplicate"] is False


def test_database_created_before_fingerprints_is_upgraded(tmp_path):
    path = tmp_path / "old.sqlite3"
    db = sqlite3.connect(path)
    db.executescript(
        "CREATE TABLE documents (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL,"
        " created_at TEXT NOT NULL);"
        "CREATE TABLE chunks (id INTEGER PRIMARY KEY AUTOINCREMENT, document_id INTEGER NOT NULL,"
        " position INTEGER NOT NULL, text TEXT NOT NULL, embedder TEXT NOT NULL,"
        " embedding BLOB NOT NULL);"
        "INSERT INTO documents (filename, created_at) VALUES ('old.txt', '2026-01-01');"
    )
    db.commit()
    db.close()
    store = Store(path)
    assert store.list_documents()[0]["filename"] == "old.txt"
    assert store.find_duplicate("anything", "x") is None


def test_hybrid_search_uses_lexical_matches_when_vector_scores_tie(tmp_path):
    import numpy as np

    store = Store(tmp_path / "hybrid.sqlite3")
    zero_vectors = np.zeros((1, 4), dtype=np.float32)
    store.add_document(
        "unrelated.txt", ["A handbook about payroll and holidays."], zero_vectors, "test"
    )
    store.add_document(
        "target.txt", ["The violet orchid policy is described here."], zero_vectors, "test"
    )

    results = store.search(np.zeros(4, dtype=np.float32), "test", 1, query_text="violet orchid")

    assert results[0].filename == "target.txt"


def test_store_readiness_ping(tmp_path):
    store = Store(tmp_path / "ready.sqlite3")
    assert store.ping() is True
