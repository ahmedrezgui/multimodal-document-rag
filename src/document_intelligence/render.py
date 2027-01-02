"""One isolated PDFium process per page. No JavaScript or embedded file handling."""

import json
import math
import subprocess
import sys
from io import BytesIO
from itertools import islice
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

if TYPE_CHECKING:
    import pypdfium2 as pdfium

from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.registry import Registry


class Region(BaseModel):
    kind: Literal["match", "image"]
    left: float = Field(ge=0, lt=1)
    top: float = Field(ge=0, lt=1)
    right: float = Field(gt=0, le=1)
    bottom: float = Field(gt=0, le=1)


def regions(page: "pdfium.PdfPage", bitmap: "pdfium.PdfBitmap", terms: list[str]) -> list[Region]:
    """Map PDF coordinates onto the actual rotated and cropped preview."""
    import pypdfium2 as pdfium

    transform = bitmap.get_posconv(page)
    found = []

    def add(kind: Literal["match", "image"], box: tuple[float, ...]) -> None:
        if not all(math.isfinite(v) for v in box):
            return
        x, y = transform.to_bitmap(*box[:2])
        u, v = transform.to_bitmap(*box[2:])
        left, right = sorted([max(0, min(1, i / bitmap.width)) for i in (x, u)])
        top, bottom = sorted([max(0, min(1, i / bitmap.height)) for i in (y, v)])
        if right > left and bottom > top:
            found.append(Region(kind=kind, left=left, top=top, right=right, bottom=bottom))

    text = page.get_textpage()
    for word in dict.fromkeys(terms):
        search = text.search(word, match_whole_word=True)
        for _ in range(8):
            match = search.get_next()
            if not match:
                break
            for i in range(min(4, text.count_rects(*match))):
                add("match", text.get_rect(i))
    images = page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE], max_depth=1)
    for obj in islice(images, 16):
        add("image", obj.get_bounds())
    return found


def _worker(store: Registry, doc_id: str, number: int, terms: list[str] | None) -> bytes:
    doc = store.get(doc_id)
    if doc is None or not 1 <= number <= len(doc.pages):
        raise IngestionError("page_not_found")
    raw = store.original(doc_id)
    if raw is None:
        raise IngestionError("page_not_found")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "document_intelligence.render", str(number)],
            input=json.dumps(terms).encode() + b"\n" + raw,
            capture_output=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise IngestionError("render_failed") from exc
    return result.stdout


def locate(store: Registry, doc_id: str, number: int, terms: list[str]) -> list[Region]:
    if len(terms) > 6 or any(not t.isalnum() or len(t) > 64 for t in terms):
        raise IngestionError("invalid_terms")
    raw = _worker(store, doc_id, number, terms)
    try:
        return TypeAdapter(list[Region]).validate_json(raw)
    except ValidationError as exc:
        raise IngestionError("render_failed") from exc


def render(store: Registry, doc_id: str, number: int) -> bytes:
    data = _worker(store, doc_id, number, None)
    if not data.startswith(b"\x89PNG"):
        raise IngestionError("render_failed")
    return data


def main() -> None:
    if sys.platform.startswith("linux"):
        import resource

        cap = 512 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    import pypdfium2 as pdfium

    terms = json.loads(sys.stdin.buffer.readline(8192))
    with pdfium.PdfDocument(sys.stdin.buffer.read(MAX_BYTES + 1)) as pdf:
        page = pdf[int(sys.argv[1]) - 1]
        w, h = page.get_size()
        if not all(math.isfinite(x) and 0 < x <= 20000 for x in (w, h)):
            raise ValueError("invalid_page_size")
        bitmap = page.render(scale=min(2, 1400 / max(w, h)))
        if terms is not None:
            sys.stdout.buffer.write(
                TypeAdapter(list[Region]).dump_json(regions(page, bitmap, terms))
            )
            return
        image = bitmap.to_pil()
        out = BytesIO()
        image.save(out, format="PNG")
        sys.stdout.buffer.write(out.getvalue())


if __name__ == "__main__":
    main()
