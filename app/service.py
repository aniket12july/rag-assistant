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
        self, settings: Settings, store: Store, embedder: Embedder, generator: Generator
    ) -> None:
        self.settings = settings
        self.store = store
        self.embedder = embedder
        self.generator = generator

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

    def retrieve(self, question: str, k: int | None = None) -> list[Hit]:
        query_vec = self.embedder.embed([question])[0]
        return self.store.search(
            query_vec, self.embedder.name, k or self.settings.top_k, query_text=question
        )

    def ask(self, question: str, k: int | None = None) -> Answer:
        hits = self.retrieve(question, k)
        if not hits:
            return Answer("No documents have been indexed yet.", [])
        return Answer(self.generator.answer(question, hits), hits)

    def seed_from_directory(self, directory: str | Path) -> int:
        """Index every supported file in `directory`. Files already indexed are skipped."""
        added = 0
        for path in sorted(Path(directory).glob("*")):
            if path.suffix.lower() in SUPPORTED_SUFFIXES and path.is_file():
                result = self.ingest(path.name, path.read_bytes())
                added += 0 if result["duplicate"] else 1
        return added
