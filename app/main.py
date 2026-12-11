import hmac
import logging

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.embeddings import get_embedder
from app.llm import get_generator
from app.schemas import AskRequest, AskResponse, DocumentInfo, Source, UploadResponse
from app.service import EmptyDocument, RagService, UnsupportedFileType
from app.store import Store

logger = logging.getLogger("rag_assistant")


def create_app(settings: Settings | None = None, service: RagService | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    if service is None:
        service = RagService(
            settings,
            Store(settings.data_dir / "rag.sqlite3"),
            get_embedder(settings),
            get_generator(settings),
        )
    rag = service

    def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
        if settings.api_key and not hmac.compare_digest(x_api_key or "", settings.api_key):
            raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header.")

    app = FastAPI(
        title="RAG Assistant",
        version="1.0.0",
        description="Upload documents and ask questions answered from their content.",
    )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post(
        "/documents",
        response_model=UploadResponse,
        status_code=201,
        dependencies=[Depends(require_api_key)],
    )
    async def upload_document(file: UploadFile) -> UploadResponse:
        limit = settings.max_upload_mb * 1024 * 1024
        data = await file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
        filename = file.filename or "upload"
        try:
            result = await run_in_threadpool(rag.ingest, filename, data)
        except UnsupportedFileType as exc:
            raise HTTPException(415, str(exc)) from exc
        except EmptyDocument as exc:
            raise HTTPException(422, str(exc)) from exc
        return UploadResponse(**result)

    @app.get(
        "/documents", response_model=list[DocumentInfo], dependencies=[Depends(require_api_key)]
    )
    def list_documents() -> list[dict]:
        return rag.store.list_documents()

    @app.delete(
        "/documents/{document_id}", status_code=204, dependencies=[Depends(require_api_key)]
    )
    def delete_document(document_id: int) -> None:
        if not rag.store.delete_document(document_id):
            raise HTTPException(404, "Document not found.")

    @app.post("/ask", response_model=AskResponse, dependencies=[Depends(require_api_key)])
    def ask(request: AskRequest) -> AskResponse:
        try:
            result = rag.ask(request.question, request.top_k)
        except Exception as exc:
            logger.exception("Question answering failed")
            raise HTTPException(502, "The embedding or language model request failed.") from exc
        return AskResponse(
            answer=result.answer,
            sources=[
                Source(
                    document_id=h.document_id,
                    filename=h.filename,
                    chunk_position=h.position,
                    score=round(h.score, 4),
                    text=h.text,
                )
                for h in result.sources
            ],
        )

    return app
