import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Hit:
    document_id: int
    filename: str
    position: int
    text: str
    score: float


class Store:
    """SQLite store for documents and chunk embeddings, searched by cosine similarity.

    Search is a brute-force matrix product, which is fine up to roughly tens of
    thousands of chunks. Beyond that, switch to a vector index or pgvector.
    """

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._cache: dict[str, tuple[np.ndarray, list[tuple[int, str, int, str]]]] = {}
        with self._lock, self._db:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    fingerprint TEXT
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL REFERENCES documents(id),
                    position INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    embedder TEXT NOT NULL,
                    embedding BLOB NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
                """
            )
            # Databases created before duplicate detection lack the fingerprint column.
            columns = [row[1] for row in self._db.execute("PRAGMA table_info(documents)")]
            if "fingerprint" not in columns:
                self._db.execute("ALTER TABLE documents ADD COLUMN fingerprint TEXT")
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_documents_fingerprint ON documents(fingerprint)"
            )

    def add_document(
        self,
        filename: str,
        chunks: list[str],
        embeddings: np.ndarray,
        embedder: str,
        fingerprint: str | None = None,
    ) -> int:
        now = datetime.now(UTC).isoformat(timespec="seconds")
        with self._lock, self._db:
            cursor = self._db.execute(
                "INSERT INTO documents (filename, created_at, fingerprint) VALUES (?, ?, ?)",
                (filename, now, fingerprint),
            )
            document_id = int(cursor.lastrowid)
            self._db.executemany(
                "INSERT INTO chunks (document_id, position, text, embedder, embedding) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (document_id, i, text, embedder, vec.astype(np.float32).tobytes())
                    for i, (text, vec) in enumerate(zip(chunks, embeddings, strict=True))
                ],
            )
            self._cache.clear()
        return document_id

    def find_duplicate(self, fingerprint: str, embedder: str) -> dict | None:
        """Return a stored document with this fingerprint that is indexed for `embedder`."""
        with self._lock:
            row = self._db.execute(
                "SELECT d.id, d.filename, COUNT(c.id) FROM documents d "
                "JOIN chunks c ON c.document_id = d.id "
                "WHERE d.fingerprint = ? AND c.embedder = ? "
                "GROUP BY d.id ORDER BY d.id LIMIT 1",
                (fingerprint, embedder),
            ).fetchone()
        return {"id": row[0], "filename": row[1], "chunks": row[2]} if row else None

    def list_documents(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT d.id, d.filename, d.created_at, COUNT(c.id) "
                "FROM documents d LEFT JOIN chunks c ON c.document_id = d.id "
                "GROUP BY d.id ORDER BY d.id"
            ).fetchall()
        return [{"id": r[0], "filename": r[1], "created_at": r[2], "chunks": r[3]} for r in rows]

    def delete_document(self, document_id: int) -> bool:
        with self._lock, self._db:
            self._db.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
            deleted = self._db.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            self._cache.clear()
        return deleted.rowcount > 0

    def search(self, query_vec: np.ndarray, embedder: str, k: int) -> list[Hit]:
        matrix, meta = self._load(embedder)
        if not meta:
            return []
        scores = matrix @ query_vec.astype(np.float32)
        order = np.argsort(-scores)[:k]
        return [
            Hit(meta[i][0], meta[i][1], meta[i][2], meta[i][3], float(scores[i])) for i in order
        ]

    def _load(self, embedder: str) -> tuple[np.ndarray, list[tuple[int, str, int, str]]]:
        with self._lock:
            if embedder in self._cache:
                return self._cache[embedder]
            rows = self._db.execute(
                "SELECT c.document_id, d.filename, c.position, c.text, c.embedding "
                "FROM chunks c JOIN documents d ON d.id = c.document_id "
                "WHERE c.embedder = ? ORDER BY c.id",
                (embedder,),
            ).fetchall()
            meta = [(r[0], r[1], r[2], r[3]) for r in rows]
            matrix = (
                np.vstack([np.frombuffer(r[4], dtype=np.float32) for r in rows])
                if rows
                else np.zeros((0, 0), dtype=np.float32)
            )
            self._cache[embedder] = (matrix, meta)
            return matrix, meta
