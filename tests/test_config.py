import pytest

from app.config import ConfigError, Settings


def test_defaults_are_valid():
    Settings().validate()


def test_real_llm_requires_a_model_name():
    with pytest.raises(ConfigError):
        Settings(llm_provider="openai").validate()


def test_openai_embeddings_require_a_model_name():
    with pytest.raises(ConfigError):
        Settings(embedding_provider="openai").validate()


def test_unknown_provider_is_rejected():
    with pytest.raises(ConfigError):
        Settings(llm_provider="nope").validate()


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ConfigError):
        Settings(chunk_size=200, chunk_overlap=200).validate()


def test_top_k_cannot_exceed_api_limit():
    with pytest.raises(ConfigError):
        Settings(top_k=21).validate()


def test_upload_limit_must_be_positive():
    with pytest.raises(ConfigError):
        Settings(max_upload_mb=0).validate()


def test_reranker_settings_validate_candidate_count():
    with pytest.raises(ConfigError, match="RERANKER_CANDIDATES"):
        Settings(top_k=5, reranker_candidates=4).validate()


def test_reranker_provider_must_be_supported():
    with pytest.raises(ConfigError, match="RERANKER_PROVIDER"):
        Settings(reranker_provider="unknown").validate()
