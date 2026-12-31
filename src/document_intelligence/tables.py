"""Conservative lookups over a complete two-column embedded-text table."""

import re
from dataclasses import dataclass

from document_intelligence.retrieval import Hit, words

HEADER = re.compile(r"(?P<key>\w+)\s+(?P<measure>\w+)\s+\((?P<unit>[a-zA-Z°µ%/]{1,12})\)")
ROW = re.compile(r"(?P<label>\w+)\s+(?P<value>[+-]?\d+(?:[.,]\d+)?)")
DEFAULT = re.compile(
    r"(?:^|[.!?]\s+|\n)(?:the\s+)?default\s+(?:\w+\s+){0,3}?"
    r"(?P<key>\w+)\s+is\s+(?P<label>\w+)(?=\.|\n|$)",
    re.IGNORECASE,
)
FILLER = frozenset(["what", "which", "is", "the", "does", "for", "of", "use", "in"])


@dataclass(frozen=True)
class Lookup:
    text: str = ""
    slots: tuple[int, ...] = ()


def lookup(question: str, context: list[Hit]) -> Lookup | None:
    """Return None outside the supported pattern, an empty result on ambiguity."""
    terms = set(words(question)) - FILLER
    sources = [
        (i, h.text) for i, h in enumerate(context, 1) if h.source != "ocr" and h.complete_page_text
    ]
    tables = []
    for i, text in sources:
        lines = text.strip().splitlines()
        if not lines:
            continue
        header = HEADER.fullmatch(lines[0].strip())
        if header and header["measure"].casefold() in terms:
            tables.append((i, header, lines[1:]))
    if not tables:
        return None
    if len(tables) != 1:
        return Lookup()
    slot, header, lines = tables[0]
    key = header["key"].casefold()
    remaining = terms - {key, header["measure"].casefold()}
    rows = {}
    for line in lines:
        row = ROW.fullmatch(line.strip())
        if not row or row["label"].casefold() in rows:
            return Lookup()
        rows[row["label"].casefold()] = row

    slots = (slot,)
    if "default" in remaining:
        links = [
            (i, text, match["label"].casefold())
            for i, text in sources
            for match in DEFAULT.finditer(text)
            if match["key"].casefold() == key
        ]
        if len(links) != 1 or key not in terms:
            return Lookup()
        link_slot, source, label = links[0]
        # The only optional qualifier is a product name from the source title.
        qualifier = remaining - {"default"}
        if qualifier and (
            len(qualifier) != 1 or not qualifier <= set(words(source.splitlines()[0]))
        ):
            return Lookup()
        slots = (link_slot, slot)
    elif len(remaining) == 1:
        label = next(iter(remaining))
    else:
        return Lookup()
    if label not in rows:
        return Lookup()
    match = rows[label]
    return Lookup(f"{match['label']} · {match['value']} {header['unit']}", slots)
