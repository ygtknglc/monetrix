"""Text out of a PDF, page by page, and split into overlapping chunks for embedding."""

import io
import re
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PdfReadError

MAX_PAGES = 200
CHUNK_CHARS = 900
OVERLAP_CHARS = 150
MAX_OCR_PAGES = 10  # recognising a page takes seconds of CPU
MAX_OCR_IMAGES = 20  # in total: a hostile page can hold thousands
MIN_OCR_PIXELS = 10_000  # smaller pictures are logos and bullets
OCR_TIMEOUT_S = 30

Ocr = Callable[[bytes], str]


class UnreadableDocument(ValueError):
    pass


@dataclass
class Chunk:
    page: int  # 1-based
    content: str


def tesseract() -> Ocr | None:
    """Recognise text on this machine, so a scan is masked like any other text before a model sees it."""
    binary = shutil.which("tesseract")
    if binary is None:
        return None

    def recognise(image: bytes) -> str:
        try:
            done = subprocess.run([binary, "stdin", "stdout", "-l", "tur+eng"], input=image,
                                  capture_output=True, timeout=OCR_TIMEOUT_S, check=True)
        except (subprocess.SubprocessError, OSError):
            return ""
        return done.stdout.decode("utf-8", "replace")

    return recognise


def read_pages(data: bytes, ocr: Ocr | None = None) -> list[str]:
    """The text of each page. A page without a text layer is read with `ocr`, if given."""
    if not data.startswith(b"%PDF-"):
        raise UnreadableDocument("Yalnız PDF dosyaları yüklenebilir.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UnreadableDocument("Şifreli PDF okunamaz.")
        if len(reader.pages) > MAX_PAGES:
            raise UnreadableDocument(f"Belge en fazla {MAX_PAGES} sayfa olabilir.")
        pages = [_clean(page.extract_text() or "") for page in reader.pages]
    except UnreadableDocument:
        raise
    except (PdfReadError, ValueError, KeyError, TypeError) as error:
        raise UnreadableDocument("PDF okunamadı.") from error
    if ocr:
        left = MAX_OCR_IMAGES
        for number in [n for n, text in enumerate(pages) if not text][:MAX_OCR_PAGES]:
            images = _images(reader.pages[number], left)
            left -= len(images)
            pages[number] = _clean(" ".join(ocr(image) for image in images))
    return pages


def _images(page, limit: int) -> list[bytes]:
    """Up to `limit` pictures on a page, as PNG. A broken or oversized one ends the page."""
    try:
        found = []
        for image in page.images:
            if len(found) >= limit:
                break
            if image.image.width * image.image.height < MIN_OCR_PIXELS:
                continue
            out = io.BytesIO()
            image.image.save(out, "PNG")
            found.append(out.getvalue())
        return found
    except Exception:  # pypdf and Pillow raise many types on hostile image data
        return []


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
