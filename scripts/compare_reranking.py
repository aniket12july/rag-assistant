"""Compare hybrid retrieval with and without cross-encoder reranking.

Requires the optional dependencies in requirements-reranker.txt. Uses a temporary
SQLite database populated from sample_docs, so it does not modify application data.
"""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.chunking import chunk_text  # noqa: E402
from app.config import Settings  # noqa: E402
from app.embeddings import get_embedder  # noqa: E402
from app.reranking import CrossEncoderReranker  # noqa: E402
from app.service import extract_text  # noqa: E402
from app.store import Store  # noqa: E402


def metrics(ranks: list[int | None], top_k: int) -> dict[str, float]:
    total = len(ranks)
    hit_at_1 = sum(rank == 1 for rank in ranks)
    hit_at_k = sum(rank is not None and rank <= top_k for rank in ranks)
    mrr = sum(1 / rank if rank is not None and rank <= top_k else 0 for rank in ranks)
    return {
        "Hit@1": hit_at_1 / total,
        f"Hit@{top_k}": hit_at_k / total,
        "MRR": mrr / total,
    }


def main() -> None:
    settings = Settings.from_env()
    if settings.reranker_candidates < settings.top_k:
        raise SystemExit("RERANKER_CANDIDATES must be at least TOP_K.")
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp) / "compare.sqlite3")
        try:
            embedder = get_embedder(settings)
            for path in sorted((ROOT / "sample_docs").glob("*")):
                if path.is_file():
                    text = extract_text(path.name, path.read_bytes())
                    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
                    if chunks:
                        fingerprint = hashlib.sha256(text.encode()).hexdigest()
                        store.add_document(
                            path.name,
                            chunks,
                            embedder.embed(chunks),
                            embedder.name,
                            fingerprint,
                        )

            questions = json.loads((ROOT / "eval" / "questions.json").read_text())
            reranker = CrossEncoderReranker(settings.reranker_model)
            baseline_rows = []
            reranked_rows = []
            for item in questions:
                query = item["question"]
                query_vec = embedder.embed([query])[0]
                candidates = store.search(
                    query_vec,
                    embedder.name,
                    settings.reranker_candidates,
                    query_text=query,
                )
                reranked = reranker.rerank(query, candidates)
                expected = item["expect"].lower()
                baseline_rank = next(
                    (
                        i
                        for i, hit in enumerate(candidates[: settings.top_k], 1)
                        if expected in hit.text.lower()
                    ),
                    None,
                )
                reranked_rank = next(
                    (
                        i
                        for i, hit in enumerate(reranked[: settings.top_k], 1)
                        if expected in hit.text.lower()
                    ),
                    None,
                )
                baseline_rows.append(baseline_rank)
                reranked_rows.append(reranked_rank)

            baseline = metrics(baseline_rows, settings.top_k)
            after = metrics(reranked_rows, settings.top_k)
            print(
                f"Questions: {len(questions)} | top_k: {settings.top_k} | "
                f"candidates: {settings.reranker_candidates}"
            )
            print(f"Reranker model: {settings.reranker_model}")
            print("\nMetric       Hybrid only   Hybrid + reranker")
            for name, value in baseline.items():
                print(f"{name:<12} {value:>8.3f}       {after[name]:>8.3f}")
        finally:
            store.close()


if __name__ == "__main__":
    main()
