"""Line-aware passages and greedy coverage of complementary question terms."""

import math
import re
from hashlib import sha256

from document_intelligence.ingestion import Document
from document_intelligence.retrieval import Hit, Index, words


def passages(doc: Document) -> list[Hit]:
    """Keep line boundaries where possible, retaining offsets into unchanged text."""
    result = []
    for page in doc.pages:
        start = 0
        while start < len(page.text):
            end = min(start + 800, len(page.text))
            if end < len(page.text):
                boundary = page.text.rfind("\n", start + 400, end)
                if boundary >= 0:
                    end = boundary + 1
            text = page.text[start:end]
            if text.strip():
                digest = sha256(text.encode()).hexdigest()
                result.append(
                    Hit(
                        id=f"{page.id}:text:{start}-{end}:{digest}:lines-v1:800",
                        text=text,
                        page=page.number,
                        complete_page_text=start == 0 and end == len(page.text),
                    )
                )
            start = end
    return result


def complementary(index: Index, question: str, k: int) -> list[Hit]:
    """Select a new page at each step, discounting previously covered evidence."""
    scores = index.sparse(question)
    candidates = [(h, row) for h, row in zip(scores, index.counts, strict=True) if h.score > 0]
    parts = [set(words(s)) for s in re.split(r"\b(?:and|et|و)\b|[,،;?؟]", question, flags=re.I)]
    parts = [p for p in parts if len(p) >= 2][:4]
    terms = dict.fromkeys(words(question))
    weights = {t: math.log((len(scores) + 1) / (index.df[t] + 0.5)) for t in terms}
    covered: set[str] = set()
    pages: set[int] = set()
    selected: list[Hit] = []
    while candidates and len(selected) < k:
        ranked = []
        for hit, row in candidates:
            # A page may contain several matching spans. Choose the span that adds most.
            gain = sum(w for term, w in weights.items() if term in row and term not in covered)
            bonus = sum(1 for part in parts if not part & covered and part.intersection(row))
            near = any(abs(hit.page - number) == 1 for number in pages)
            score = (
                hit.score
                if not pages
                else (0.45 * hit.score + gain + bonus + (0.15 * gain if near else 0))
            )
            ranked.append(hit.model_copy(update={"score": score}))
        best = min(ranked, key=lambda h: (-h.score, h.page, h.id))
        selected.append(best)
        covered.update(words(best.text))
        pages.add(best.page)
        candidates = [(h, c) for h, c in candidates if h.page != best.page]
    return selected
