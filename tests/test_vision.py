from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from document_intelligence.ingestion import IngestionError
from document_intelligence.local import LocalModels
from document_intelligence.registry import Registry
from document_intelligence.render import render
from document_intelligence.search import Search
from document_intelligence.vision import Reading, Relevance


def test_render_and_scope(tmp_path: Path, corpus: Path) -> None:
    store = Registry(tmp_path)
    doc = store.add((corpus / "atlas.pdf").read_bytes(), "atlas.pdf")
    with Image.open(BytesIO(render(store, doc.id, 3))) as image:
        assert image.format == "PNG"
        assert max(image.size) <= 1400
    for number in (0, 4):
        with pytest.raises(IngestionError, match="page_not_found"):
            render(store, doc.id, number)
    with pytest.raises(IngestionError):
        Search(store, "unknown", "bm25")


def test_visual_and_ocr_are_distinct(
    tmp_path: Path, corpus: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = Registry(tmp_path)
    doc = store.add((corpus / "delta-smoke.pdf").read_bytes(), "delta.pdf")
    assert not Search(store, doc.id, "bm25").query("archive")
    monkeypatch.setenv("DI_LOCAL_MODELS", "true")
    monkeypatch.setattr(LocalModels, "digest", lambda *_: "version")
    responses = iter(
        [
            Reading(has_visible_words=True, transcription="Archive code"),
            Reading(has_visible_words=False, transcription="imagined"),
            Relevance(relevance="unrelated"),
            Relevance(relevance="direct"),
        ]
    )

    def generate(*args: object) -> object:
        assert args[-1][0].startswith(b"\x89PNG")
        return next(responses)

    monkeypatch.setattr(LocalModels, "generate", generate)
    for _ in range(2):
        hits = Search(store, doc.id, "ocr").query("archive")
        assert hits[0].source == "ocr" and hits[0].page == 1
    result = Search(store, doc.id, "visual").query("diagram")
    assert result[0].source == "image" and result[0].page == 2
    assert not result[0].text
