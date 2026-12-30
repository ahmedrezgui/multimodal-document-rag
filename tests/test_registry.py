import json
import sqlite3
import sys
from pathlib import Path

import pytest

from document_intelligence.cli import main
from document_intelligence.ingestion import IngestionError
from document_intelligence.registry import Registry, StorageError


def test_atomic_registry_and_scoped_delete(corpus: Path, tmp_path: Path) -> None:
    store = Registry(tmp_path)
    data = (corpus / "atlas.pdf").read_bytes()
    first = store.add(data, "atlas.pdf")
    second = store.add((corpus / "orion.pdf").read_bytes(), "orion.pdf")
    repeat = store.add(data, "copy.pdf")
    assert repeat.id == first.id != second.id
    assert repeat.warnings == {3: "no_text"}
    assert Registry(tmp_path).recent() == [repeat, second]
    with sqlite3.connect(store.path) as db:
        assert (
            db.execute("SELECT original FROM documents WHERE id=?", (first.id,)).fetchone()[0]
            == data
        )
    db.close()
    assert not store.delete("unknown")
    assert store.delete(first.id)
    assert store.get(first.id) is None
    assert store.get(second.id) is not None


@pytest.mark.parametrize("name", ["../../file.pdf", "a\\b.pdf", "a\n.pdf", "manual.txt", ".pdf"])
def test_unsafe_name_never_creates_storage(name: str, tmp_path: Path) -> None:
    store = Registry(tmp_path)
    with pytest.raises(IngestionError, match="invalid_name"):
        store.add(b"bad", name)
    assert not store.path.exists()


def test_storage_error(tmp_path: Path) -> None:
    file = tmp_path / "file"
    file.touch()
    with pytest.raises(StorageError, match="storage_unavailable"):
        Registry(file).recent()


def test_cli_lifecycle(
    corpus: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("DI_STORAGE_DIR", str(tmp_path))

    def invoke(*args: str) -> object:
        monkeypatch.setattr(sys, "argv", ["folio", *args])
        assert main() == 0
        return json.loads(capsys.readouterr().out)

    summary = invoke("ingest", str(corpus / "atlas.pdf"))
    assert invoke("list") == [summary]
    doc_id = summary["id"]
    assert "Drift" in invoke("inspect", doc_id)["pages"][0]["text"]
    assert invoke("delete", doc_id) == {"deleted": doc_id}
    assert invoke("list") == []
    monkeypatch.setattr(sys, "argv", ["folio", "inspect", doc_id])
    assert main() == 1
    assert json.loads(capsys.readouterr().err) == {"error": "document_not_found"}
