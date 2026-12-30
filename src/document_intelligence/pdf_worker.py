"""Private stdin/stdout protocol for the short-lived PDF parser."""

import logging
import sys
from hashlib import sha256
from io import BytesIO

import pypdf

from document_intelligence.ingestion import (
    MAX_BYTES,
    MAX_CHARACTERS,
    MAX_PAGES,
    Chunking,
    Document,
    IngestionError,
    Page,
    make_chunks,
)


def extract(data: bytes, settings: Chunking) -> Document:
    reader = pypdf.PdfReader(BytesIO(data), strict=True, xref_stream_maximum_entries=100_000)
    if reader.is_encrypted:
        raise IngestionError("encrypted")
    if not 1 <= len(reader.pages) <= MAX_PAGES:
        raise IngestionError("page_limit")

    digest = sha256(data).hexdigest()
    document_id = f"doc_{digest}"
    pages = []
    characters = 0
    for number, source in enumerate(reader.pages, start=1):
        page_id = f"{document_id}:p{number}"
        try:
            text = source.extract_text()
            text.encode("utf-8")
            warning = None if text.strip() else "no_text"
        except (MemoryError, RecursionError):
            raise
        except Exception:
            # A damaged page must not renumber later evidence or expose parser errors.
            text, warning = "", "extraction_failed"
        if warning is None:
            try:
                if len(source.images):
                    warning = "contains_images"
            except (MemoryError, RecursionError):
                raise
            except Exception:
                # A broken image resource does not invalidate already extracted text.
                warning = "image_check_failed"
        characters += len(text)
        if characters > MAX_CHARACTERS:
            raise IngestionError("text_limit")
        pages.append(
            Page(
                id=page_id,
                number=number,
                text=text,
                warning=warning,
                chunks=make_chunks(page_id, text, settings),
            )
        )
    return Document(
        id=document_id,
        sha256=digest,
        byte_count=len(data),
        parser=f"pypdf/{pypdf.__version__}",
        chunking=settings,
        pages=pages,
    )


def main() -> int:
    logging.disable(logging.CRITICAL)
    if sys.platform.startswith("linux"):
        import resource

        cap = 512 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    settings = Chunking(characters=int(sys.argv[1]))
    try:
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        result = extract(data, settings)
        sys.stdout.buffer.write(result.model_dump_json().encode())
        return 0
    except IngestionError as exc:
        code = str(exc)
    except MemoryError:
        code = "memory_limit"
    except Exception:
        code = "invalid_pdf"
    sys.stdout.buffer.write(code.encode())
    return 2


if __name__ == "__main__":
    sys.exit(main())
