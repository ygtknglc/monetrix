import pytest
from helpers import pdf

from app.documents.extract import MAX_PAGES, UnreadableDocument, chunk_pages, read_pages


def test_reads_text_page_by_page():
    assert read_pages(pdf("Invoice 2026-14 due 30 days", "", "Second   page")) == [
        "Invoice 2026-14 due 30 days", "", "Second page"]


@pytest.mark.parametrize("data", [b"PK\x03\x04 not a pdf", b"", b"%PDF-1.4 broken"])
def test_rejects_what_is_not_a_readable_pdf(data):
    with pytest.raises(UnreadableDocument):
        read_pages(data)


def test_rejects_too_many_pages():
    with pytest.raises(UnreadableDocument, match="sayfa"):
        read_pages(pdf(*["x"] * (MAX_PAGES + 1)))


def test_short_pages_are_one_chunk_each_and_empty_pages_none():
    chunks = chunk_pages(["kira sözleşmesi", "", "ödeme vadesi 30 gün"])
    assert [(c.page, c.content) for c in chunks] == [(1, "kira sözleşmesi"), (3, "ödeme vadesi 30 gün")]


def test_long_text_splits_on_words_with_overlap():
    words = [f"w{n}" for n in range(400)]
    chunks = chunk_pages([" ".join(words)], size=200, overlap=50)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.content) <= 200
        assert all(word in words for word in chunk.content.split())  # no word was cut in half
    for first, second in zip(chunks, chunks[1:]):
        assert first.content.split()[-1] in second.content.split()  # neighbours share text
    covered = {word for chunk in chunks for word in chunk.content.split()}
    assert covered == set(words)


def test_one_long_word_still_ends():
    chunks = chunk_pages(["x" * 1000], size=300, overlap=50)
    assert "".join(c.content for c in chunks).count("x") >= 1000
    assert all(len(c.content) <= 300 for c in chunks)
