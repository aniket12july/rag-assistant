import hmac
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.embeddings import get_embedder
from app.llm import get_generator
from app.observability import new_request_id
from app.ratelimit import RateLimiter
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
    limiter = RateLimiter(settings.ask_rate_limit_per_minute)
    if settings.seed_dir:
        added = rag.seed_from_directory(settings.seed_dir)
        logger.info("Seeded %d document(s) from %s", added, settings.seed_dir)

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

    @app.get("/ready")
    def ready() -> dict:
        try:
            rag.store.ping()
        except Exception as exc:
            logger.exception("Readiness check failed")
            raise HTTPException(503, "The document store is unavailable.") from exc
        return {"status": "ready", "database": "ok"}

    @app.get(
        "/observability/stats",
        dependencies=[Depends(require_api_key)],
    )
    def observability_stats() -> dict:
        """Return process-local request and stage metrics; no prompts or document text."""
        return rag.observability.snapshot()

    frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    assets_dir = frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    def root() -> Response:
        index_file = frontend_dist / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
        return RedirectResponse("/docs")

    @app.post(
        "/documents",
        response_model=UploadResponse,
        status_code=201,
        dependencies=[Depends(require_api_key)],
    )
    async def upload_document(file: UploadFile, response: Response) -> UploadResponse:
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
        if result["duplicate"]:
            response.status_code = 200  # already indexed; nothing was created
        logger.info(
            "Document ingestion completed",
            extra={
                "document_id": result["id"],
                "chunks": result["chunks"],
                "duplicate": result["duplicate"],
            },
        )
        return UploadResponse(**result)

    @app.get("/documents", response_model=list[DocumentInfo])
    def list_documents() -> list[dict]:
        """List indexed documents; this read-only endpoint is public."""
        return rag.store.list_documents()

    @app.delete(
        "/documents/{document_id}", status_code=204, dependencies=[Depends(require_api_key)]
    )
    def delete_document(document_id: int) -> None:
        if not rag.store.delete_document(document_id):
            raise HTTPException(404, "Document not found.")

    # With PUBLIC_ASK=true, anyone can ask questions; uploads and deletes still need the key.
    ask_dependencies = [] if settings.public_ask else [Depends(require_api_key)]

    @app.post("/ask", response_model=AskResponse, dependencies=ask_dependencies)
    def ask(request: AskRequest, response: Response) -> AskResponse:
        if not limiter.allow():
            raise HTTPException(429, "Too many questions right now. Try again in a minute.")
        request_id = new_request_id()
        response.headers["X-Request-ID"] = request_id
        try:
            result = rag.ask(request.question, request.top_k, request_id=request_id)
        except Exception as exc:
            logger.exception("Question answering failed")
            raise HTTPException(
                502,
                "The embedding or language model request failed.",
                headers={"X-Request-ID": request_id},
            ) from exc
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
