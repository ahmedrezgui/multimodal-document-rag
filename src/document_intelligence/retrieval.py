"""Exact, document-scoped retrieval with one best evidence span per physical page."""

import itertools
import math
import re
from collections import Counter
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, Field

from document_intelligence.ingestion import Document
from document_intelligence.local import EMBED, MULTILINGUAL, LocalModels, Vectors
from document_intelligence.registry import Registry

type Method = Literal["bm25", "dense", "hybrid", "reranked"]


class Hit(BaseModel):
    id: str
    page: int
    text: str
    source: Literal["text", "ocr", "image"] = "text"
    score: float = 0.0
    complete_page_text: bool = Field(default=False, exclude=True)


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


def fuse(*rankings: list[Hit]) -> list[Hit]:
    """Fuse page ranks, retaining the first supporting span per page."""
    scores: Counter[int] = Counter()
    evidence = {}
    for ranking in rankings:
        seen = set()
        for rank, hit in enumerate(ranking, 1):
            if hit.page in seen:
                continue
            seen.add(hit.page)
            scores[hit.page] += 1 / (60 + rank)
            evidence.setdefault(hit.page, hit)
    return best_pages(
        [hit.model_copy(update={"score": scores[p]}) for p, hit in evidence.items()], len(evidence)
    )


def rerank(question: str, hits: list[Hit]) -> list[Hit]:
    """Use unique term coverage then adjacent term matches, preserving RRF ties."""
    query = words(question)
    terms = set(query)
    pairs = set(itertools.pairwise(query))

    def key(hit: Hit) -> tuple[int, int]:
        row = words(hit.text)
        return len(terms.intersection(row)), len(pairs.intersection(itertools.pairwise(row)))

    return sorted(hits, key=key, reverse=True)


class BM25:
    def __init__(self, spans: list[Hit]) -> None:
        self.spans = spans
        self.counts = [Counter(words(h.text)) for h in self.spans]
        self.df = Counter(term for row in self.counts for term in row)
        self.average = sum(row.total() for row in self.counts) / max(1, len(self.counts)) or 1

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


class Index(BM25):
    def __init__(
        self, doc: Document, readings: list[Hit] | None = None, *, passages: list[Hit] | None = None
    ) -> None:
        self.doc = doc
        self.spans = (
            passages
            if passages is not None
            else [
                Hit(
                    id=c.id,
                    page=p.number,
                    text=p.text[c.start : c.end],
                    complete_page_text=c.start == 0 and c.end == len(p.text) and len(p.text) <= 800,
                )
                for p in doc.pages
                for c in p.chunks
            ]
        )
        self.spans.extend(h for h in readings or [] if h.text.strip())
        super().__init__(self.spans)
        self.vectors: list[list[float]] = []

    def prepare(self, models: LocalModels, store: Registry | None = None) -> None:
        if not self.spans:
            return
        signature = sha256("|".join(h.id for h in self.spans).encode()).hexdigest()
        model = models.embedding
        key = f"{self.doc.parser}:{model}:{models.digest(model)}:{signature}"
        slot = "dense" if model == EMBED else "dense-qwen"
        cached = store.feature(self.doc.id, slot, key) if store else None
        if cached:
            self.vectors = Vectors.model_validate_json(cached).embeddings
            return
        self.vectors = models.embed([h.text for h in self.spans])
        if store:
            store.save_feature(
                self.doc.id, slot, key, Vectors(embeddings=self.vectors).model_dump_json()
            )

    def search(
        self, question: str, method: Method, k: int, models: LocalModels | None = None
    ) -> list[Hit]:
        if not 1 <= k <= 10 or not 1 <= len(question.strip()) <= 500:
            raise ValueError("invalid_query")
        if method == "bm25":
            return best_pages(self.sparse(question), k)
        if models is None or method not in ("dense", "hybrid", "reranked"):
            raise ValueError("invalid_method")
        if not self.spans:
            return []
        prompt = question
        if models.embedding == MULTILINGUAL:
            prompt = "Instruct: Retrieve passages that answer the question\nQuery: " + question
        query = models.embed([prompt])[0]
        results = [
            hit.model_copy(update={"score": cosine(query, vector)})
            for hit, vector in zip(self.spans, self.vectors, strict=True)
        ]
        if method == "dense":
            return best_pages(results, k)
        merged = fuse(best_pages(self.sparse(question), 20), best_pages(results, 20))
        return (rerank(question, merged) if method == "reranked" else merged)[:k]
