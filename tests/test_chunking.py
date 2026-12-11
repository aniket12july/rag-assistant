import pytest

from app.chunking import chunk_text


def test_short_paragraphs_are_merged_up_to_the_limit():
    text = "one two\n\nthree four\n\nfive six"
    assert chunk_text(text, chunk_size=100, overlap=10) == ["one two\n\nthree four\n\nfive six"]


def test_chunks_never_exceed_size():
    text = " ".join(f"word{i}" for i in range(500))
    chunks = chunk_text(text, chunk_size=200, overlap=40)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)


def test_long_paragraph_chunks_overlap():
    text = " ".join(f"w{i}" for i in range(300))
    chunks = chunk_text(text, chunk_size=200, overlap=50)
    first_words = set(chunks[0].split())
    second_words = set(chunks[1].split())
    assert first_words & second_words


def test_no_text_is_lost():
    text = " ".join(f"w{i}" for i in range(300))
    chunks = chunk_text(text, chunk_size=200, overlap=50)
    assert set(" ".join(chunks).split()) == set(text.split())


def test_empty_text_gives_no_chunks():
    assert chunk_text("  \n\n  ") == []


def test_invalid_overlap_is_rejected():
    with pytest.raises(ValueError):
        chunk_text("text", chunk_size=100, overlap=100)
