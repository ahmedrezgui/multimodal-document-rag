"""Build and query a single document using an explicit retrieval method."""

from typing import Literal

from document_intelligence.ingestion import IngestionError
from document_intelligence.local import LocalModels
from document_intelligence.registry import Registry
from document_intelligence.retrieval import Hit, Index, Method, fuse
from document_intelligence.vision import transcribe, visual

type Mode = Method | Literal["ocr", "visual", "multimodal"]
MODES = ("bm25", "dense", "hybrid", "reranked", "ocr", "visual", "multimodal")


class Search:
    def __init__(self, store: Registry, doc_id: str, mode: Mode) -> None:
        doc = store.get(doc_id)
        if not doc:
            raise IngestionError("document_not_found")
        self.store = store
        self.mode = mode
        self.models = None if mode == "bm25" else LocalModels()
        readings = transcribe(doc, store, self.models) if mode == "ocr" and self.models else []
        self.index = Index(doc, readings)
        if self.models and mode not in {"ocr", "visual", "multimodal"}:
            self.index.prepare(self.models, store)

    def query(self, question: str, k: int = 3) -> list[Hit]:
        if not 1 <= len(question.strip()) <= 500 or not 1 <= k <= 10:
            raise IngestionError("invalid_query")
        if self.mode in {"visual", "multimodal"} and self.models:
            pixels = visual(self.index, self.store, self.models, question, 6)
            if self.mode == "multimodal":
                return fuse(pixels, self.index.search(question, "bm25", 6))[:k]
            return pixels[:k]
        method = "bm25" if self.mode == "ocr" else self.mode
        return self.index.search(question, method, k, self.models)
