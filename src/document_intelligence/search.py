"""Build and query a single document using an explicit retrieval method."""

from typing import Literal

from document_intelligence.coverage import complementary, passages
from document_intelligence.ingestion import IngestionError
from document_intelligence.local import EMBED, MULTILINGUAL, LocalModels
from document_intelligence.registry import Registry
from document_intelligence.reranking import listwise
from document_intelligence.retrieval import Hit, Index, Method, fuse
from document_intelligence.vision import transcribe, visual

type Mode = (
    Method
    | Literal["ocr", "visual", "multimodal", "coverage", "lines", "qwen", "qwen_hybrid", "listwise"]
)
CPU_MODES = ("bm25", "lines", "coverage")
STANDARD_MODES = (*CPU_MODES, "dense", "hybrid", "reranked", "ocr", "visual", "multimodal")
MODES = (*STANDARD_MODES, "qwen", "qwen_hybrid", "listwise")


class Search:
    def __init__(self, store: Registry, doc_id: str, mode: Mode) -> None:
        doc = store.get(doc_id)
        if not doc:
            raise IngestionError("document_not_found")
        self.store = store
        self.mode = mode
        embedding = MULTILINGUAL if mode in {"qwen", "qwen_hybrid"} else EMBED
        self.models = None if mode in CPU_MODES else LocalModels(embedding=embedding)
        readings = transcribe(doc, store, self.models) if mode == "ocr" and self.models else []
        self.index = Index(
            doc, readings, passages=passages(doc) if mode in {"lines", "coverage"} else None
        )
        if self.models and mode not in {"ocr", "visual", "multimodal", "listwise"}:
            self.index.prepare(self.models, store)

    def query(self, question: str, k: int = 3) -> list[Hit]:
        if not 1 <= len(question.strip()) <= 500 or not 1 <= k <= 10:
            raise IngestionError("invalid_query")
        if self.mode in {"visual", "multimodal"} and self.models:
            pixels = visual(self.index, self.store, self.models, question, 6)
            if self.mode == "multimodal":
                return fuse(pixels, self.index.search(question, "bm25", 6))[:k]
            return pixels[:k]
        if self.mode == "listwise" and self.models:
            hits = self.index.search(question, "bm25", max(k, 4))
            return listwise(self.models, question, hits)[:k]
        if self.mode == "coverage":
            return complementary(self.index, question, k)
        method = "bm25" if self.mode in {"ocr", "lines"} else self.mode
        if self.mode in {"qwen", "qwen_hybrid"}:
            method = "dense" if self.mode == "qwen" else "hybrid"
        return self.index.search(question, method, k, self.models)
