"""Pixel-based ranking and separate, explicitly derived transcription."""

import base64
import json
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

from document_intelligence.ingestion import Document
from document_intelligence.local import VISION, LocalModels, ModelError
from document_intelligence.registry import Registry
from document_intelligence.render import render
from document_intelligence.retrieval import Hit, Index, best_pages


class Reading(BaseModel):
    has_visible_words: bool
    transcription: str = Field(max_length=2000)


class Relevance(BaseModel):
    relevance: Literal["direct", "partial", "unrelated"]


def thumbnail(png: bytes, edge: int = 672) -> bytes:
    with Image.open(BytesIO(png)) as image:
        image.thumbnail((edge, edge))
        output = BytesIO()
        image.save(output, format="PNG")
        return output.getvalue()


RENDER_VERSION = f"pdfium2-{version('pypdfium2')}:pillow-{version('pillow')}:v1"


def page_image(store: Registry, doc_id: str, number: int) -> bytes:
    """Reuse at most six 840-pixel candidate rasters per PDF across queries."""
    key = f"{RENDER_VERSION}:840"
    slot = f"image:{(number - 1) % 6}"
    fingerprint = f"{key}:p{number}"
    cached = store.feature(doc_id, slot, fingerprint)
    if cached:
        return base64.b64decode(cached, validate=True)
    image = thumbnail(render(store, doc_id, number), 840)
    store.save_feature(doc_id, slot, fingerprint, base64.b64encode(image).decode("ascii"))
    return image


def transcribe(doc: Document, store: Registry, models: LocalModels) -> list[Hit]:
    """OCR fallback only on pages that have no extractable text."""
    pages = [p for p in doc.pages if not p.text.strip()]
    if len(pages) > 6:
        raise ModelError("ocr_page_limit")
    readings = []
    for page in pages:
        key = f"{models.digest(VISION)}:{RENDER_VERSION}:ocr-v2"
        kind = f"ocr:{page.number}"
        raw = store.feature(doc.id, kind, key)
        if raw is None:
            result = models.generate(
                "Act as an OCR engine. Copy printed words verbatim. Never describe a picture.",
                "Does this image contain printed letters? Set has_visible_words to false "
                "and return an empty string if there are none. Otherwise transcribe them.",
                Reading,
                [thumbnail(render(store, doc.id, page.number), 960)],
            )
            raw = result.model_dump_json()
            store.save_feature(doc.id, kind, key, raw)
        reading = Reading.model_validate_json(raw)
        text = reading.transcription if reading.has_visible_words else ""
        digest = sha256(text.encode()).hexdigest()
        readings.append(
            Hit(id=f"{page.id}:ocr:{digest}", page=page.number, text=text, source="ocr")
        )
    return readings


def visual(index: Index, store: Registry, models: LocalModels, question: str, k: int) -> list[Hit]:
    """Score rendered pixels directly. No OCR or captions are used as a proxy."""
    doc = index.doc
    shortlist = [h.page for h in index.search(question, "bm25", 3)]
    shortlist.extend(p.number for p in doc.pages if p.warning)
    shortlist.extend(p.number for p in doc.pages)
    numbers = (
        sorted(dict.fromkeys(shortlist))
        if len(doc.pages) <= 6
        else list(dict.fromkeys(shortlist))[:6]
    )
    ranked = []
    for number in numbers:
        page = doc.pages[number - 1]
        result = models.generate(
            "Evaluate whether a single document image supplies evidence. "
            "Choose direct if it answers the question, partial if it provides a necessary "
            "part, unrelated if the evidence is absent. Do not infer missing facts.",
            json.dumps({"question": question}, ensure_ascii=False),
            Relevance,
            [page_image(store, doc.id, number)],
        )
        ranked.append(
            Hit(
                id=page.id + ":image",
                page=page.number,
                text=page.text[:800],
                complete_page_text=len(page.text) <= 800,
                source="image",
                score={"direct": 2, "partial": 1, "unrelated": 0}[result.relevance],
            )
        )
    return best_pages(ranked, k)
