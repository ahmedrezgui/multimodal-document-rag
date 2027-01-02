from pathlib import Path

from document_intelligence.coverage import complementary, passages
from document_intelligence.ingestion import ingest
from document_intelligence.registry import Registry
from document_intelligence.retrieval import Index
from document_intelligence.search import Search


def test_exact_boundaries_and_new_terms(corpus: Path) -> None:
    doc = ingest((corpus / "atlas.pdf").read_bytes())
    page = doc.pages[0]
    page.text = "x" * 600 + "\n" + "y" * 900
    spans = [h for h in passages(doc) if h.page == 1]
    assert [len(h.text) for h in spans] == [601, 800, 100]
    assert "".join(h.text for h in spans) == page.text
    assert len({h.id for h in spans}) == 3
    assert not any(h.complete_page_text for h in spans)
    for p, text in zip(
        doc.pages, ["loop voltage", "loop voltage", "current is stable"], strict=True
    ):
        p.text = text
    idx = Index(doc, passages=passages(doc))
    question = "loop voltage and current"
    assert [h.page for h in idx.search(question, "bm25", 2)] == [1, 2]
    hits = complementary(idx, question, 2)
    assert [h.page for h in hits] == [1, 3]
    assert all(h.complete_page_text for h in hits)
    assert complementary(idx, question, 3)[:2] == hits
    assert not complementary(idx, "missing", 3)


def test_cpu_methods_never_load_models(tmp_path: Path, corpus: Path, monkeypatch) -> None:
    monkeypatch.setenv("DI_LOCAL_MODELS", "false")
    store = Registry(tmp_path)
    doc = store.add((corpus / "atlas.pdf").read_bytes(), "atlas.pdf")
    for mode in ["lines", "coverage"]:
        search = Search(store, doc.id, mode)
        assert [h.page for h in search.query("Burst", 3)] == [2]
        assert search.models is None
