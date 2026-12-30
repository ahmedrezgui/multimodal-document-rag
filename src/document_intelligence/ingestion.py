"""Bounded PDF ingestion and provenance, independent of HTTP and storage."""

import subprocess
import sys
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 100
MAX_CHARACTERS = 500_000
TIMEOUT_SECONDS = 15


class IngestionError(Exception):
    """A stable failure code safe to expose without parser or document content."""


class Chunking(BaseModel):
    model_config = ConfigDict(frozen=True)
    characters: int = Field(default=800, ge=64, le=4096)


class Chunk(BaseModel):
    id: str
    region_id: str
    start: int
    end: int


class Page(BaseModel):
    id: str
    number: int
    text: str
    warning: Literal["no_text", "extraction_failed", "contains_images", "image_check_failed"] | None
    chunks: list[Chunk]


class Document(BaseModel):
    id: str
    sha256: str
    byte_count: int
    parser: str
    chunking: Chunking
    pages: list[Page]


def make_chunks(page_id: str, text: str, settings: Chunking) -> list[Chunk]:
    """Index half-open Unicode character spans in the unmodified page text."""
    chunks = []
    width = settings.characters
    for start in range(0, len(text), width):
        end = min(start + width, len(text))
        segment = text[start:end]
        if not segment.strip():
            continue
        digest = sha256(segment.encode()).hexdigest()
        region = f"{page_id}:text:{start}-{end}:{digest}"
        chunks.append(
            Chunk(id=f"{region}:fixed-v1:{width}", region_id=region, start=start, end=end)
        )
    return chunks


def ingest(data: bytes, settings: Chunking | None = None) -> Document:
    """Run one parser in a disposable process so a timeout stops the actual work."""
    settings = settings or Chunking()
    if len(data) > MAX_BYTES:
        raise IngestionError("too_large")
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise IngestionError("invalid_pdf")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "document_intelligence.pdf_worker", str(settings.characters)],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise IngestionError("timeout") from exc
    except OSError as exc:
        raise IngestionError("worker_failed") from exc

    if result.returncode == 2 and result.stdout in (
        b"invalid_pdf",
        b"encrypted",
        b"page_limit",
        b"text_limit",
        b"memory_limit",
    ):
        raise IngestionError(result.stdout.decode())
    if result.returncode:
        raise IngestionError("worker_failed")
    try:
        return Document.model_validate_json(result.stdout)
    except ValidationError as exc:
        raise IngestionError("worker_failed") from exc
