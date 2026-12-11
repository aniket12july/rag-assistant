"""Measure retrieval quality on a small question set.

For each question, check whether the expected phrase appears in the top-k retrieved
chunks. Prints hit rate at k and mean reciprocal rank (MRR). It uses the embedder
from your environment settings and a throwaway database, so it never touches real data.
"""

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.embeddings import get_embedder  # noqa: E402
from app.llm import ExtractiveGenerator  # noqa: E402
from app.service import RagService  # noqa: E402
from app.store import Store  # noqa: E402


def main() -> None:
    settings = Settings.from_env()
    with tempfile.TemporaryDirectory() as tmp:
        service = RagService(
            settings,
            Store(Path(tmp) / "eval.sqlite3"),
            get_embedder(settings),
            ExtractiveGenerator(),
        )
        for doc in sorted((ROOT / "sample_docs").glob("*")):
            service.ingest(doc.name, doc.read_bytes())

        questions = json.loads((ROOT / "eval" / "questions.json").read_text())
        hits_at_1 = 0
        hits_at_k = 0
        reciprocal_ranks = 0.0
        for item in questions:
            results = service.retrieve(item["question"])
            rank = next(
                (i for i, h in enumerate(results, 1) if item["expect"].lower() in h.text.lower()),
                None,
            )
            hits_at_1 += rank == 1
            hits_at_k += rank is not None
            reciprocal_ranks += 1 / rank if rank else 0.0
            status = f"rank {rank}" if rank else "MISS"
            print(f"{status:7} {item['question']}")

        n = len(questions)
        print(f"\nembedder: {service.embedder.name}  top_k: {settings.top_k}")
        print(f"Hit@1: {hits_at_1}/{n} = {hits_at_1 / n:.0%}")
        print(f"Hit@{settings.top_k}: {hits_at_k}/{n} = {hits_at_k / n:.0%}")
        print(f"MRR: {reciprocal_ranks / n:.3f}")


if __name__ == "__main__":
    main()
