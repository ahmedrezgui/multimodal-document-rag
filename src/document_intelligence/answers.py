"""Bounded generation. Only server-selected evidence can become a citation."""

import json
import re
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from document_intelligence.local import LocalModels
from document_intelligence.registry import Registry
from document_intelligence.render import render
from document_intelligence.retrieval import Hit, words
from document_intelligence.tables import lookup
from document_intelligence.vision import thumbnail

type AnswerMode = Literal["none", "extract", "local", "lookup", "linked"]
type Status = Literal["supported", "insufficient", "conflicting"]
STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "what",
        "which",
        "how",
        "is",
        "do",
        "does",
        "can",
        "and",
        "to",
        "for",
        "of",
        "in",
        "on",
        "from",
        "are",
        "this",
        "that",
        "le",
        "la",
        "les",
        "un",
        "une",
        "est",
        "du",
        "des",
        "de",
        "d",
        "l",
        "et",
        "quel",
        "quelle",
        "que",
        "pour",
        "en",
    ]
)
UNSAFE = re.compile(
    r"https?://|www\.|\bpage\s*#?\s*\d|\[[0-9]+\]|ignore (?:all |any )?(?:previous |prior )?"
    r"instructions|system prompt|reveal (?:a |the )?secret",
    re.I,
)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(max_length=800)
    sources: list[int] = Field(max_length=3)
    status: Status


class Claim(BaseModel):
    text: str
    citations: list[str]


class Answer(BaseModel):
    status: Status
    text: str = ""
    citations: list[str] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)


class Generator(Protocol):
    def generate(self, question: str, context: list[Hit]) -> Draft: ...


class Extract:
    """Conservative literal excerpt baseline. No paraphrasing or arithmetic."""

    def generate(self, question: str, context: list[Hit]) -> Draft:
        terms = set(words(question)) - STOP
        for i, hit in enumerate(context, 1):
            if hit.source != "text":
                continue
            for line in hit.text.splitlines():
                if (
                    terms
                    and terms.issubset(words(line))
                    and len(line) <= 400
                    and not UNSAFE.search(line)
                ):
                    return Draft(status="supported", answer=line, sources=[i])
        return Draft(status="insufficient", answer="", sources=[])


class TableLookup:
    """Carry the unit from the header and cite any selector used to find the row."""

    def try_lookup(self, question: str, context: list[Hit]) -> Draft | None:
        result = lookup(question, context)
        if result is None:
            return None
        if not result.slots or any(UNSAFE.search(context[i - 1].text) for i in result.slots):
            return Draft(status="insufficient", answer="", sources=[])
        return Draft(status="supported", answer=result.text, sources=list(result.slots))

    def generate(self, question: str, context: list[Hit]) -> Draft:
        return self.try_lookup(question, context) or Draft(
            status="insufficient", answer="", sources=[]
        )


class LocalGenerator:
    def __init__(self, models: LocalModels, store: Registry, doc_id: str) -> None:
        self.models, self.store, self.doc_id = models, store, doc_id

    def generate(self, question: str, context: list[Hit]) -> Draft:
        resolved = TableLookup().try_lookup(question, context)
        if resolved is not None:
            return resolved
        sources = []
        images = []
        for i, hit in enumerate(context, 1):
            source = {"source": i, "kind": hit.source, "excerpt": hit.text}
            if hit.source == "image":
                images.append(thumbnail(render(self.store, self.doc_id, hit.page), 560))
                source["image_number"] = len(images)
            sources.append(source)
        return self.models.generate(
            "Answer only from the supplied evidence, in the question language. "
            "Set status to supported if evidence answers the question. If evidence is missing, "
            "set status to insufficient. If sources disagree, set status to conflicting. "
            "Do not invent values. Return the shortest precise answer including units. "
            "Do not put URLs, page numbers or references in the answer. List only the "
            "1-based source numbers that support it in sources. If insufficient, use empty "
            "answer and sources. OCR is fallible. Inspect attached images directly. "
            "Include all sources needed to connect a label to a value. "
            "Use only words, values and units justified by those sources.",
            json.dumps({"question": question, "evidence": sources}, ensure_ascii=False),
            Draft,
            images,
        )


MEASUREMENT = re.compile(
    r"(?<!\w)([+\-]?(?:[.,\u066b]?\d+)(?:[.,\u066b]\d+)*)(?:[ \t]*"
    r"(%|٪|°[CF]|km/h|m/s|[mµnkMGT]?(?:V|A|W|Wh|Hz|Pa|J|s|m|g|L)|cm|kg|h|min)(?!\w))?"
)


def quantities(text: str) -> set[tuple[str, str]]:
    """Keep sign, decimal precision and recognized unit together."""
    return set(MEASUREMENT.findall(text.replace("\u2212", "-")))


def linked(question: str, hits: list[Hit]) -> Answer:
    """Require a separately supported answer for each explicit subquestion."""
    parts = [part.strip() for part in re.split("[;؛]", question)]
    if not 2 <= len(parts) <= 3 or not all(parts):
        return Answer(status="insufficient")
    claims = []
    for part in parts:
        result = answer(part, hits, TableLookup())
        if result.status != "supported":
            if TableLookup().try_lookup(part, hits[:3]) is not None:
                return Answer(status="insufficient")
            result = answer(part, hits, Extract())
        if result.status != "supported":
            return Answer(status="insufficient")
        claims.append(Claim(text=result.text, citations=result.citations))
    return Answer(
        status="supported",
        text="\n".join(c.text for c in claims),
        citations=list(dict.fromkeys(i for c in claims for i in c.citations)),
        claims=claims,
    )


def answer(question: str, hits: list[Hit], generator: Generator) -> Answer:
    context = [hit.model_copy(update={"text": hit.text[:800]}) for hit in hits[:3]]
    abstain = Answer(status="insufficient")
    if not context:
        return abstain
    draft = generator.generate(question, context)
    if draft.status == "insufficient" or UNSAFE.search(draft.answer):
        return abstain
    if not draft.sources or any(i < 1 or i > len(context) for i in draft.sources):
        return abstain
    citations = list(dict.fromkeys(context[i - 1].id for i in draft.sources))
    if draft.status == "conflicting":
        return Answer(status="conflicting", citations=citations) if len(citations) > 1 else abstain
    if not draft.answer.strip() or draft.answer.strip().casefold() in {
        "insufficient",
        "conflicting",
        "unknown",
        "supported",
    }:
        return abstain
    cited = [h for h in context if h.id in citations]
    if all(h.source != "image" or h.text.strip() for h in cited):
        # A resolved table explicitly binds its header unit to a specific row.
        values = quantities(draft.answer)
        observed = set().union(*(quantities(h.text) for h in cited))
        if not values.issubset(observed):
            resolved = TableLookup().try_lookup(question, context)
            if resolved != draft:
                return abstain
        # Lexical support is a conservative guard, not a proof of entailment.
        evidence_terms = set(words(" ".join(h.text for h in cited)))
        claims = set(words(draft.answer)) - STOP
        if not claims or not claims.issubset(evidence_terms):
            return abstain
    return Answer(status="supported", text=draft.answer.strip(), citations=citations)
