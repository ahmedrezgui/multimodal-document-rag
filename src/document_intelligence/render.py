"""One isolated PDFium process per page. No JavaScript or embedded file handling."""

import math
import subprocess
import sys
from io import BytesIO

from document_intelligence.ingestion import MAX_BYTES, IngestionError
from document_intelligence.registry import Registry


def render(store: Registry, doc_id: str, number: int) -> bytes:
    doc = store.get(doc_id)
    if doc is None or not 1 <= number <= len(doc.pages):
        raise IngestionError("page_not_found")
    raw = store.original(doc_id)
    if raw is None:
        raise IngestionError("page_not_found")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "document_intelligence.render", str(number)],
            input=raw,
            capture_output=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise IngestionError("render_failed") from exc
    if not result.stdout.startswith(b"\x89PNG"):
        raise IngestionError("render_failed")
    return result.stdout


def main() -> None:
    if sys.platform.startswith("linux"):
        import resource

        cap = 512 * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    import pypdfium2 as pdfium

    with pdfium.PdfDocument(sys.stdin.buffer.read(MAX_BYTES + 1)) as pdf:
        page = pdf[int(sys.argv[1]) - 1]
        w, h = page.get_size()
        if not all(math.isfinite(x) and 0 < x <= 20000 for x in (w, h)):
            raise ValueError("invalid_page_size")
        image = page.render(scale=min(2, 1400 / max(w, h))).to_pil()
        out = BytesIO()
        image.save(out, format="PNG")
        sys.stdout.buffer.write(out.getvalue())


if __name__ == "__main__":
    main()
