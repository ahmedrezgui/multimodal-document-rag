from pathlib import Path

import pytest

from document_intelligence.local import EMBED, MULTILINGUAL, LocalModels, ModelError
from document_intelligence.registry import Registry
from document_intelligence.search import Search


def test_models_keep_independent_caches(
    tmp_path: Path, corpus: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DI_LOCAL_MODELS", "true")
    calls = []

    def fake(self, path, body=None):
        if path == "tags":
            return {"models": [{"name": m, "digest": "same"} for m in (EMBED, MULTILINGUAL)]}
        assert path == "embed"
        calls.append(body)
        size = 384 if body["model"] == EMBED else 1024
        return {"embeddings": [[1] * size for _ in body["input"]]}

    monkeypatch.setattr(LocalModels, "call", fake)
    db = Registry(tmp_path)
    key = db.add((corpus / "atlas.pdf").read_bytes(), "a.pdf").id
    for method in ("dense", "qwen", "qwen_hybrid", "dense"):
        assert Search(db, key, method).query("voltage", 2)
    assert len(calls) == 6
    assert calls[2]["model"] == MULTILINGUAL
    assert not calls[2]["input"][0].startswith("Instruct:")
    assert calls[3]["input"] == calls[4]["input"]
    assert calls[3]["input"][0].endswith("Query: voltage")
    assert calls[5]["input"] == ["voltage"]


def test_embedding_shape_and_model_are_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DI_LOCAL_MODELS", "true")
    with pytest.raises(ModelError, match="invalid_embedding"):
        LocalModels(embedding="unknown")
    models = LocalModels(embedding=MULTILINGUAL)
    monkeypatch.setattr(models, "digest", lambda *_: "digest")
    monkeypatch.setattr(models, "call", lambda *_: {"embeddings": [[0] * 384]})
    with pytest.raises(ModelError, match="invalid_model_response"):
        models.embed(["question"])
