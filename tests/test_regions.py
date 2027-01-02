from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from document_intelligence.ingestion import IngestionError
from document_intelligence.registry import Registry
from document_intelligence.render import locate, render


@pytest.mark.parametrize("angle", [0, 90])
def test_matches_align_with_printed_pixels(tmp_path: Path, corpus: Path, angle: int) -> None:
    pdf = PdfReader(corpus / "atlas.pdf")
    writer = PdfWriter()
    writer.add_page(pdf.pages[1].rotate(angle))
    buf = BytesIO()
    writer.write(buf)
    store = Registry(tmp_path)
    key = store.add(buf.getvalue(), "sample.pdf").id
    boxes = locate(store, key, 1, ["burst", "burst", "missing"])
    assert len(boxes) == 1 and boxes[0].kind == "match"
    box = boxes[0]
    with Image.open(BytesIO(render(store, key, 1))) as img:
        left, top, right, bottom = (
            box.left * img.width,
            box.top * img.height,
            box.right * img.width,
            box.bottom * img.height,
        )
        assert (right - left > bottom - top) == (angle == 0)
        assert img.crop((left, top, right, bottom)).convert("L").getextrema()[0] < 100


def test_image_bounds_and_scope(tmp_path: Path, corpus: Path) -> None:
    store = Registry(tmp_path)
    key = store.add((corpus / "atlas.pdf").read_bytes(), "atlas.pdf").id
    boxes = locate(store, key, 3, ["burst"])
    assert len(boxes) == 1 and boxes[0].kind == "image"
    assert boxes[0].left == pytest.approx(66 / 612, abs=0.002)
    for terms in [["x"] * 7, [""], ["a\x00b"], ["x" * 65]]:
        with pytest.raises(IngestionError, match="invalid_terms"):
            locate(store, key, 1, terms)
    with pytest.raises(IngestionError, match="page_not_found"):
        locate(store, key, 4, [])
