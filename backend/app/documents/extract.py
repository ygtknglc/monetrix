"""Text out of a PDF, page by page, and split into overlapping chunks for embedding."""

import io
import re
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_PAGES = 200
CHUNK_CHARS = 900
OVERLAP_CHARS = 150


class UnreadableDocument(ValueError):
    pass


@dataclass
class Chunk:
    page: int  # 1-based
    content: str


def read_pages(data: bytes) -> list[str]:
    """The text of each page. Scanned pages without a text layer come back empty."""
    if not data.startswith(b"%PDF-"):
        raise UnreadableDocument("Yalnız PDF dosyaları yüklenebilir.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UnreadableDocument("Şifreli PDF okunamaz.")
        if len(reader.pages) > MAX_PAGES:
            raise UnreadableDocument(f"Belge en fazla {MAX_PAGES} sayfa olabilir.")
        return [_clean(page.extract_text() or "") for page in reader.pages]
    except UnreadableDocument:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as error:
        raise UnreadableDocument("PDF okunamadı.") from error


def chunk_pages(pages: list[str], size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[Chunk]:
    """Split each page on word boundaries into pieces of about `size` characters that share `overlap`."""
    chunks = []
    for number, text in enumerate(pages, start=1):
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                space = text.rfind(" ", start + size // 2, end)
                end = space if space > start else end
            piece = text[start:end].strip()
            if piece:
                chunks.append(Chunk(number, piece))
            if end >= len(text):
                break
            next_start = max(end - overlap, start + 1)
            space = text.find(" ", next_start, end)  # start the next piece on a whole word
            start = space + 1 if space != -1 else next_start
    return chunks


def _clean(text: str) -> str:
    text = text.replace("\x00", "")
    return re.sub(r"\s+", " ", text).strip()
