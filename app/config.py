import os
from dataclasses import dataclass
from pathlib import Path


class ConfigError(ValueError):
    """Raised when the environment configuration is invalid."""


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path("./data")
    embedding_provider: str = "local"
    embedding_model: str = ""
    llm_provider: str = "extractive"
    llm_model: str = ""
    api_key: str = ""
    top_k: int = 4
    chunk_size: int = 800
    chunk_overlap: int = 100
    max_upload_mb: int = 10
    seed_dir: str = ""
    public_ask: bool = False
    ask_rate_limit_per_minute: int = 0
    reranker_provider: str = "none"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_candidates: int = 20

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        settings = cls(
            data_dir=Path(env.get("DATA_DIR", "./data")),
            embedding_provider=env.get("EMBEDDING_PROVIDER", "local").strip().lower(),
            embedding_model=env.get("EMBEDDING_MODEL", "").strip(),
            llm_provider=env.get("LLM_PROVIDER", "extractive").strip().lower(),
            llm_model=env.get("LLM_MODEL", "").strip(),
            api_key=env.get("API_KEY", "").strip(),
            top_k=int(env.get("TOP_K", "4")),
            chunk_size=int(env.get("CHUNK_SIZE", "800")),
            chunk_overlap=int(env.get("CHUNK_OVERLAP", "100")),
            max_upload_mb=int(env.get("MAX_UPLOAD_MB", "10")),
            seed_dir=env.get("SEED_DIR", "").strip(),
            public_ask=env.get("PUBLIC_ASK", "false").strip().lower() in {"1", "true", "yes"},
            ask_rate_limit_per_minute=int(env.get("ASK_RATE_LIMIT_PER_MINUTE", "0")),
            reranker_provider=env.get("RERANKER_PROVIDER", "none").strip().lower(),
            reranker_model=env.get(
                "RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2"
            ).strip(),
            reranker_candidates=int(env.get("RERANKER_CANDIDATES", "20")),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if self.embedding_provider not in {"local", "openai"}:
            raise ConfigError("EMBEDDING_PROVIDER must be 'local' or 'openai'")
        if self.embedding_provider == "openai" and not self.embedding_model:
            raise ConfigError("EMBEDDING_MODEL is required when EMBEDDING_PROVIDER=openai")
        if self.llm_provider not in {"extractive", "openai", "anthropic"}:
            raise ConfigError("LLM_PROVIDER must be 'extractive', 'openai' or 'anthropic'")
        if self.llm_provider != "extractive" and not self.llm_model:
            raise ConfigError("LLM_MODEL is required when LLM_PROVIDER is openai or anthropic")
        if self.chunk_size < 100:
            raise ConfigError("CHUNK_SIZE must be at least 100")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ConfigError("CHUNK_OVERLAP must be >= 0 and smaller than CHUNK_SIZE")
        if self.ask_rate_limit_per_minute < 0:
            raise ConfigError("ASK_RATE_LIMIT_PER_MINUTE must be 0 (off) or higher")
        if not 1 <= self.top_k <= 20:
            raise ConfigError("TOP_K must be between 1 and 20")
        if self.max_upload_mb < 1:
            raise ConfigError("MAX_UPLOAD_MB must be at least 1")
        if self.reranker_provider not in {"none", "cross_encoder"}:
            raise ConfigError("RERANKER_PROVIDER must be 'none' or 'cross_encoder'")
        if self.reranker_provider == "cross_encoder" and not self.reranker_model:
            raise ConfigError("RERANKER_MODEL is required when reranking is enabled")
        if self.reranker_candidates < self.top_k or self.reranker_candidates > 100:
            raise ConfigError("RERANKER_CANDIDATES must be between TOP_K and 100")
