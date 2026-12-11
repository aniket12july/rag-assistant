import io
from dataclasses import dataclass
from pathlib import PurePath

from pypdf import PdfReader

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
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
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
        embeddings = self.embedder.embed(chunks)
        document_id = self.store.add_document(filename, chunks, embeddings, self.embedder.name)
        return {"id": document_id, "filename": filename, "chunks": len(chunks)}

    def retrieve(self, question: str, k: int | None = None) -> list[Hit]:
        query_vec = self.embedder.embed([question])[0]
        return self.store.search(query_vec, self.embedder.name, k or self.settings.top_k)

    def ask(self, question: str, k: int | None = None) -> Answer:
        hits = self.retrieve(question, k)
        if not hits:
            return Answer("No documents have been indexed yet.", [])
        return Answer(self.generator.answer(question, hits), hits)
