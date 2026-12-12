import hashlib
import io
from dataclasses import dataclass
from pathlib import Path, PurePath

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.chunking import chunk_text
from app.config import Settings
from app.embeddings import Embedder
from app.llm import Generator
from app.observability import Observability, new_request_id
from app.reranking import CrossEncoderReranker, Reranker
from app.store import Hit, Store

SUPPORTED_SUFFIXES = {".txt", ".md", ".pdf"}


class UnsupportedFileType(ValueError):
    pass


class EmptyDocument(ValueError):
    pass


@dataclass(frozen=True)
class Answer:
    answer: str
    sources: list[Hit]


def extract_text(filename: str, data: bytes) -> str:
    suffix = PurePath(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise UnsupportedFileType(f"Unsupported file type '{suffix}'. Use .txt, .md or .pdf.")
    if suffix == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data), strict=True)
            if reader.is_encrypted:
                raise EmptyDocument("Password-protected PDFs are not supported.")
            return "\n\n".join(page.extract_text() or "" for page in reader.pages)
        except PdfReadError as exc:
            raise EmptyDocument("The PDF could not be read. Check that it is a valid PDF.") from exc
    return data.decode("utf-8", errors="replace")


class RagService:
    def __init__(
        self,
        settings: Settings,
        store: Store,
        embedder: Embedder,
        generator: Generator,
        reranker: Reranker | None = None,
        observability: Observability | None = None,
    ) -> None:
        self.settings = settings
        self.store = store
        self.embedder = embedder
        self.generator = generator
        self.observability = observability or Observability()
        self.reranker = reranker
        if self.reranker is None and settings.reranker_provider == "cross_encoder":
            self.reranker = CrossEncoderReranker(settings.reranker_model)

    def ingest(self, filename: str, data: bytes) -> dict:
        text = extract_text(filename, data)
        chunks = chunk_text(text, self.settings.chunk_size, self.settings.chunk_overlap)
        if not chunks:
            raise EmptyDocument("The document contains no extractable text.")
        # The fingerprint covers the text and the chunk settings, so changing the chunk
        # size or the embedder and uploading again re-indexes the file instead of being skipped.
        settings_key = f"{self.settings.chunk_size}:{self.settings.chunk_overlap}\n"
        fingerprint = hashlib.sha256((settings_key + text).encode()).hexdigest()
        existing = self.store.find_duplicate(fingerprint, self.embedder.name)
        if existing:
            return {**existing, "duplicate": True}
        embeddings = self.embedder.embed(chunks)
        document_id = self.store.add_document(
            filename, chunks, embeddings, self.embedder.name, fingerprint
        )
        return {"id": document_id, "filename": filename, "chunks": len(chunks), "duplicate": False}

    def retrieve(
        self,
        question: str,
        k: int | None = None,
        timings: dict[str, float] | None = None,
    ) -> list[Hit]:
        timings = timings if timings is not None else {}
        with self.observability.measure(timings, "query_embedding"):
            query_vec = self.embedder.embed([question])[0]
        requested_k = k or self.settings.top_k
        candidate_k = (
            max(self.settings.reranker_candidates, requested_k)
            if self.reranker is not None
            else requested_k
        )
        with self.observability.measure(timings, "hybrid_retrieval"):
            hits = self.store.search(
                query_vec, self.embedder.name, candidate_k, query_text=question
            )
        if self.reranker is not None:
            with self.observability.measure(timings, "reranking"):
                hits = self.reranker.rerank(question, hits)
        return hits[:requested_k]

    def ask(self, question: str, k: int | None = None, request_id: str | None = None) -> Answer:
        request_id = request_id or new_request_id()
        timings: dict[str, float] = {}
        sources: list[Hit] = []
        error_stage = None
        error_type = None
        try:
            sources = self.retrieve(question, k, timings)
            if not sources:
                return Answer("No documents have been indexed yet.", [])
            try:
                with self.observability.measure(timings, "generation"):
                    answer = self.generator.answer(question, sources)
            except Exception:
                error_stage = "generation"
                raise
            return Answer(answer, sources)
        except Exception as exc:
            error_type = type(exc).__name__
            if error_stage is None:
                # The most recently measured stage is the stage that failed.
                error_stage = next(reversed(timings), "retrieval")
                if error_stage not in {"query_embedding", "hybrid_retrieval", "reranking"}:
                    error_stage = "retrieval"
            raise
        finally:
            source_refs = [
                {
                    "document_id": hit.document_id,
                    "chunk_position": hit.position,
                    "score": round(hit.score, 4),
                }
                for hit in sources
            ]
            self.observability.finish(request_id, timings, source_refs, error_stage, error_type)

    def seed_from_directory(self, directory: str | Path) -> int:
        """Index every supported file in `directory`. Files already indexed are skipped."""
        added = 0
        for path in sorted(Path(directory).glob("*")):
            if path.suffix.lower() in SUPPORTED_SUFFIXES and path.is_file():
                result = self.ingest(path.name, path.read_bytes())
                added += 0 if result["duplicate"] else 1
        return added
