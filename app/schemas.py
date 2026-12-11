from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int | None = Field(default=None, ge=1, le=20)


class Source(BaseModel):
    document_id: int
    filename: str
    chunk_position: int
    score: float
    text: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


class DocumentInfo(BaseModel):
    id: int
    filename: str
    created_at: str
    chunks: int


class UploadResponse(BaseModel):
    id: int
    filename: str
    chunks: int
    duplicate: bool = False
