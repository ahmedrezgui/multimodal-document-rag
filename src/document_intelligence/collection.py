"""Joint keyword ranking over a bounded explicit document selection."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from document_intelligence.coverage import passages
from document_intelligence.registry import Registry
from document_intelligence.retrieval import BM25, Hit


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    document_ids: list[Annotated[str, StringConstraints(pattern=r"^doc_[0-9a-f]{64}$")]] = Field(
        min_length=2, max_length=5
    )
    k: int = Field(default=5, ge=1, le=10)

    @field_validator("document_ids")
    @classmethod
    def unique(cls, ids: list[str]) -> list[str]:
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate document")
        return ids


class ScopedHit(Hit):
    document_id: str


def collect(store: Registry, scope: Selection) -> list[ScopedHit]:
    """Compute global span statistics once. Page identity includes the document."""
    spans = []
    owners = {}
    for doc in store.selected(scope.document_ids):
        for hit in passages(doc):
            owners[hit.id] = doc.id
            spans.append(hit)
    candidates = BM25(spans).sparse(scope.question)
    results = []
    seen = set()
    for hit in sorted(candidates, key=lambda h: (-h.score, owners[h.id], h.page, h.id)):
        key = (owners[hit.id], hit.page)
        if hit.score <= 0 or key in seen:
            continue
        results.append(ScopedHit(document_id=key[0], **hit.model_dump()))
        seen.add(key)
        if len(results) == scope.k:
            break
    return results
