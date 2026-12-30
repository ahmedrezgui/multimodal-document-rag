"""Exact, document-scoped retrieval with one best evidence span per physical page."""

import math
import re
from collections import Counter
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel

from document_intelligence.ingestion import Document
from document_intelligence.local import EMBED, LocalModels, Vectors
from document_intelligence.registry import Registry

type Method = Literal["bm25", "dense"]


class Hit(BaseModel):
    id: str
    page: int
    text: str
    source: Literal["text", "ocr", "image"] = "text"
    score: float = 0.0


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", text.casefold())


def cosine(a: list[float], b: list[float]) -> float:
    denom = math.hypot(*a) * math.hypot(*b)
    return math.sumprod(a, b) / denom if denom else 0.0


def best_pages(items: list[Hit], k: int) -> list[Hit]:
    pages: dict[int, Hit] = {}
    for hit in sorted(items, key=lambda h: (-h.score, h.page, h.id)):
        if hit.score > 0:
            pages.setdefault(hit.page, hit)
    return list(pages.values())[:k]


class Index:
    def __init__(self, doc: Document) -> None:
        self.doc = doc
        self.spans = [
            Hit(id=c.id, page=p.number, text=p.text[c.start : c.end])
            for p in doc.pages
            for c in p.chunks
        ]
        self.counts = [Counter(words(h.text)) for h in self.spans]
        self.df = Counter(term for row in self.counts for term in row)
        self.average = sum(row.total() for row in self.counts) / max(1, len(self.counts)) or 1
        self.vectors: list[list[float]] = []

    def prepare(self, models: LocalModels, store: Registry | None = None) -> None:
        if not self.spans:
            return
        signature = sha256("|".join(h.id for h in self.spans).encode()).hexdigest()
        key = f"{self.doc.parser}:{EMBED}:{models.digest(EMBED)}:{signature}"
        cached = store.feature(self.doc.id, "dense", key) if store else None
        if cached:
            self.vectors = Vectors.model_validate_json(cached).embeddings
            return
        self.vectors = models.embed([h.text for h in self.spans])
        if store:
            store.save_feature(
                self.doc.id, "dense", key, Vectors(embeddings=self.vectors).model_dump_json()
            )

    def sparse(self, question: str) -> list[Hit]:
        n = len(self.spans)
        terms = dict.fromkeys(words(question))
        scores = []
        for hit, row in zip(self.spans, self.counts, strict=True):
            norm = 1.2 * (0.25 + 0.75 * row.total() / self.average)
            score = sum(
                math.log((n + 1) / (self.df[t] + 0.5)) * row[t] * 2.2 / (row[t] + norm)
                for t in terms
                if t in row
            )
            scores.append(hit.model_copy(update={"score": score}))
        return scores

    def search(
        self, question: str, method: Method, k: int, models: LocalModels | None = None
    ) -> list[Hit]:
        if not 1 <= k <= 10 or not 1 <= len(question.strip()) <= 500:
            raise ValueError("invalid_query")
        if method == "bm25":
            return best_pages(self.sparse(question), k)
        if models is None or method != "dense":
            raise ValueError("invalid_method")
        if not self.spans:
            return []
        query = models.embed([question])[0]
        results = [
            hit.model_copy(update={"score": cosine(query, vector)})
            for hit, vector in zip(self.spans, self.vectors, strict=True)
        ]
        return best_pages(results, k)
