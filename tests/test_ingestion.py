import subprocess
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest
from pydantic import ValidationError
from pypdf import PageObject, PdfWriter

from document_intelligence import ingestion, pdf_worker
from document_intelligence.ingestion import Chunking, IngestionError, ingest, make_chunks


def test_page_identity_and_round_trip(corpus: Path) -> None:
    data = (corpus / "orion.pdf").read_bytes()
    doc = ingest(data)
    assert doc == ingest(data)
    assert doc.sha256 == sha256(data).hexdigest()
    assert doc.id == f"doc_{doc.sha256}"
    assert doc.parser.startswith("pypdf/")
    assert [p.number for p in doc.pages] == [1, 2, 3]
    assert "défaut" in doc.pages[0].text
    assert "720" in doc.pages[1].text
    assert doc.pages[2].warning == "no_text"
    assert not doc.pages[2].chunks
    for page in doc.pages:
        assert page.id == f"{doc.id}:p{page.number}"
        for chunk in page.chunks:
            assert chunk.region_id.startswith(page.id + ":text:")
            assert page.text[chunk.start : chunk.end].strip()


def test_chunk_boundaries_and_scope() -> None:
    text = "é🛠" * 70
    config = Chunking(characters=64)
    chunks = make_chunks("A", text, config)
    assert [(c.start, c.end) for c in chunks] == [(0, 64), (64, 128), (128, 140)]
    assert "".join(text[c.start : c.end] for c in chunks) == text
    assert chunks != make_chunks("B", text, config)
    assert chunks != make_chunks("A", text, Chunking())
    assert not make_chunks("A", "   ", config)
    with pytest.raises(ValidationError):
        Chunking(characters=0)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "invalid_pdf"),
        (b"<html>", "invalid_pdf"),
        (b"%PDF-1.7\ntruncated", "invalid_pdf"),
        (b"%PDF-1.7\ninvalid\n%%EOF", "invalid_pdf"),
        (b"x" * (ingestion.MAX_BYTES + 1), "too_large"),
    ],
    ids=["empty", "html", "truncated", "invalid", "large"],
)
def test_rejected_input(data: bytes, code: str) -> None:
    with pytest.raises(IngestionError, match=code):
        ingest(data)


@pytest.mark.parametrize("encrypted", [True, False])
def test_rejects_passwords_and_page_overflow(encrypted: bool) -> None:
    writer = PdfWriter()
    for _ in range(1 if encrypted else ingestion.MAX_PAGES + 1):
        writer.add_blank_page(100, 100)
    if encrypted:
        writer.encrypt("password")
    buffer = BytesIO()
    writer.write(buffer)
    with pytest.raises(IngestionError, match="encrypted" if encrypted else "page_limit"):
        ingest(buffer.getvalue())


def test_page_failure_and_text_limit(corpus: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    data = (corpus / "atlas.pdf").read_bytes()
    monkeypatch.setattr(pdf_worker, "MAX_CHARACTERS", 2)
    with pytest.raises(IngestionError, match="text_limit"):
        pdf_worker.extract(data, Chunking())

    def fail(_: PageObject) -> str:
        raise ValueError("private content")

    monkeypatch.setattr(PageObject, "extract_text", fail)
    result = pdf_worker.extract(data, Chunking())
    assert len(result.pages) == 3
    assert all(p.warning == "extraction_failed" and not p.text for p in result.pages)


def test_image_failure_preserves_text(corpus: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def damaged_image(_: PageObject) -> None:
        raise ValueError("damaged image")

    monkeypatch.setattr(PageObject, "images", property(damaged_image))
    doc = pdf_worker.extract((corpus / "atlas.pdf").read_bytes(), Chunking())
    assert doc.pages[0].warning == "image_check_failed"
    assert "Drift" in doc.pages[0].text
    assert doc.pages[0].chunks
    assert doc.pages[2].warning == "no_text"


def test_parser_timeout(corpus: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def hang(*args: object, **kwargs: object) -> None:
        assert kwargs["timeout"] == ingestion.TIMEOUT_SECONDS
        raise subprocess.TimeoutExpired("worker", 1)

    monkeypatch.setattr(subprocess, "run", hang)
    with pytest.raises(IngestionError, match="timeout"):
        ingest((corpus / "atlas.pdf").read_bytes())
