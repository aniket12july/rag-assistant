import numpy as np

from app.embeddings import HashingEmbedder


def test_vectors_are_normalised():
    vectors = HashingEmbedder().embed(["alpha beta gamma", "delta"])
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0)


def test_shared_words_score_higher_than_unrelated_text():
    embedder = HashingEmbedder()
    query, related, unrelated = embedder.embed(
        ["password length rules", "the password must have a minimum length", "pizza oven recipe"]
    )
    assert query @ related > query @ unrelated


def test_empty_text_does_not_produce_nan():
    vector = HashingEmbedder().embed([""])
    assert not np.isnan(vector).any()
