from pathlib import Path

import pytest

from document_intelligence.ingestion import ingest
from document_intelligence.local import LocalModels, ModelError
from document_intelligence.metrics import page_metrics
from document_intelligence.registry import Registry
from document_intelligence.retrieval import Hit, Index, best_pages, cosine, fuse, rerank


def test_fusion_and_reranking() -> None:
    a = Hit(id="a", page=1, text="input voltage", score=9999)
    b = Hit(id="b", page=2, text="voltage", score=0.01)
    fused = fuse([a, b], [b, b])
    assert [h.page for h in fused] == [2, 1]
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert rerank("input voltage", fused)[0].page == 1
    assert [h.page for h in fuse([a, b], [b, a])] == [1, 2]
    assert not fuse([], [])


def test_sparse(corpus: Path) -> None:
    index = Index(ingest((corpus / "atlas.pdf").read_bytes()))
    assert [h.page for h in index.search("BURST", "bm25", 3)] == [2]
    assert not index.search("absent", "bm25", 2)
    with pytest.raises(ValueError):
        index.search(" ", "bm25", 2)
    hits = [Hit(id=str(i), page=p, text="x", score=2) for i, p in enumerate([2, 1, 1])]
    assert [h.id for h in best_pages(hits, 2)] == ["1", "0"]


def test_dense_index_and_lifecycle(
    corpus: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DI_LOCAL_MODELS", "false")
    with pytest.raises(ModelError):
        LocalModels()
    monkeypatch.setenv("DI_LOCAL_MODELS", "true")
    models = LocalModels()
    calls = []

    def embed(texts: list[str]) -> list[list[float]]:
        calls.append(texts)
        return [[1, 0] if "Burst" in t else [0, 1] for t in texts]

    monkeypatch.setattr(models, "embed", embed)
    monkeypatch.setattr(models, "digest", lambda _: "v1")
    db = Registry(tmp_path)
    doc_id = db.add((corpus / "atlas.pdf").read_bytes(), "x.pdf").id
    doc = db.get(doc_id)
    assert doc
    index = Index(doc)
    index.prepare(models, db)
    index.prepare(models, db)
    assert len(calls) == 1
    assert index.search("Burst", "dense", 2, models)[0].page == 2
    monkeypatch.setattr(models, "digest", lambda _: "v2")
    index.prepare(models, db)
    assert len(calls) == 3
    db.save_feature(doc_id, "test", "v1", "hello")
    db.delete(doc_id)
    assert db.feature(doc_id, "test", "v1") is None
    assert cosine([0, 0], [1, 2]) == 0


def test_page_metrics() -> None:
    assert page_metrics([3, 3, 1], {1, 2}, 2) == pytest.approx(
        {"recall": 0.5, "mrr": 0.5, "ndcg": 0.386852807}
    )
    assert page_metrics([], {1}, 3) == {"recall": 0, "mrr": 0, "ndcg": 0}
    assert page_metrics([1], {1}, 1)["ndcg"] == 1
    with pytest.raises(ValueError):
        page_metrics([1], set(), 2)
