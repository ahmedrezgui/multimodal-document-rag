import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pytest

from document_intelligence.energy import prepare_energy, sources

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "benchmark/v3/sources.json"


def test_reviewed_inventory() -> None:
    docs = sources(MANIFEST)
    inventory = {}
    counts = Counter()
    for doc in docs:
        rows = doc.questions(MANIFEST.parent)
        inventory[doc.key] = (doc.split, doc.language, len(rows))
        counts.update(q["kind"] for q in rows)
    assert inventory == {
        "sdes": ("development", "fr", 20),
        "irena": ("development", "ar", 30),
        "fit": ("held-out", "en", 20),
        "uk": ("held-out", "en", 20),
    }
    assert counts["cross-page"] == 8
    assert counts["unanswerable"] == 8


@pytest.mark.parametrize("field", ["family", "key", "sha256"])
def test_reject_leakage(tmp_path: Path, field: str) -> None:
    docs = json.loads(MANIFEST.read_bytes())
    docs[-1][field] = docs[0][field]
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(docs))
    with pytest.raises(ValueError, match=r"crosses splits|Duplicate source"):
        sources(path)


def test_only_selected_inputs_needed_and_revisions_checked(tmp_path: Path) -> None:
    docs = json.loads(MANIFEST.read_bytes())
    docs = [docs[0], docs[-1]]
    fake = b"test-only input"
    source = docs[0]
    source.update(bytes=len(fake), sha256=sha256(fake).hexdigest())
    pdf = tmp_path / "sdes.pdf"
    labels = tmp_path / "sdes.jsonl"
    staged = tmp_path / "staged"
    staged.mkdir()
    path = tmp_path / "sources.json"
    path.write_text(json.dumps(docs))
    labels.write_bytes((MANIFEST.parent / labels.name).read_bytes())
    with pytest.raises(ValueError, match="Missing"):
        prepare_energy(path, tmp_path, staged, "development")
    pdf.write_bytes(b"x" * len(fake))
    with pytest.raises(ValueError, match="PDF revision"):
        prepare_energy(path, tmp_path, staged, "development")
    pdf.write_bytes(fake)
    metadata, rows = prepare_energy(path, tmp_path, staged, "development")
    assert len(metadata["documents"]) == 1
    assert {q["document"] for q in rows} == {"sdes"}
    assert list(staged.iterdir()) == [staged / pdf.name]
    labels.write_bytes(labels.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Labels differ"):
        prepare_energy(path, tmp_path, staged, "development")
