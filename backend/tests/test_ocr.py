import io
import shutil

import pytest
from helpers import pdf
from PIL import Image, ImageDraw, ImageFont
from test_documents import WordEmbedder

from app.documents import extract
from app.documents.embed import get_embedder
from app.main import app

needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")


def scan(*pages):
    """A PDF whose pages are pictures of text, as a scanner makes."""
    images = []
    for lines in pages:
        image = Image.new("L", (1240, 1754), 255)
        draw = ImageDraw.Draw(image)
        for row, line in enumerate(lines):
            draw.text((100, 150 + row * 90), line, font=ImageFont.load_default(size=48), fill=0)
        images.append(image)
    out = io.BytesIO()
    images[0].save(out, "PDF", save_all=True, append_images=images[1:], resolution=150)
    return out.getvalue()


def test_a_scan_has_no_text_without_ocr():
    assert extract.read_pages(scan(["TOTAL 8400"])) == [""]


def test_only_pages_without_text_are_read_and_only_up_to_the_limit():
    seen = []
    data = scan(*[["x"]] * (extract.MAX_OCR_PAGES + 2))
    pages = extract.read_pages(data, ocr=lambda image: seen.append(image) or "  read   text ")
    assert len(seen) == extract.MAX_OCR_PAGES
    assert pages[0] == "read text" and pages[-1] == ""
    assert extract.read_pages(pdf("typed already"), ocr=lambda image: pytest.fail("not needed")) == ["typed already"]


def test_the_number_of_pictures_and_tiny_ones_are_limited(monkeypatch):
    seen = []
    monkeypatch.setattr(extract, "MAX_OCR_IMAGES", 2)
    extract.read_pages(scan(["a"], ["b"], ["c"]), ocr=lambda image: seen.append(image) or "x")
    assert len(seen) == 2
    tiny = io.BytesIO()
    Image.new("L", (40, 40), 255).save(tiny, "PDF")
    assert extract.read_pages(tiny.getvalue(), ocr=lambda image: pytest.fail("too small to hold text")) == [""]


@needs_tesseract
def test_tesseract_reads_a_scanned_invoice():
    [text] = extract.read_pages(scan(["DENEME TOPTAN", "Invoice date 01.12.2026", "Total 8400,00 TL"]),
                                ocr=extract.tesseract())
    assert "DENEME TOPTAN" in text and "8400" in text and "01.12.2026" in text


@needs_tesseract
def test_an_uploaded_scan_becomes_a_searchable_document(client, owner, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_embedder, WordEmbedder)
    response = client.post("/documents", headers=owner,
                           files={"file": ("scan.pdf", scan(["DENEME TOPTAN", "Total 8400,00 TL"]))})
    assert response.status_code == 201, response.text
