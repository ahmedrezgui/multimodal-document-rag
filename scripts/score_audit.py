"""Summarize the human-reviewed visual answers separately from page overlap."""

import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1] / "benchmark"


def score(rows: list[dict], labels: dict[str, set[int]]) -> dict:
    if len(rows) != len(labels) or {r["id"] for r in rows} != labels.keys():
        raise ValueError("Expected one review per question")
    counts = Counter()
    covered = total = cited = 0
    coverage = []
    for row in rows:
        gold = labels[row["id"]]
        pages = set(row["cited"])
        if not pages.issubset(row["pages"]):
            raise ValueError("Citation outside retrieval")
        counts[row["judgment"]] += 1
        covered += len(pages & gold)
        total += len(gold)
        cited += len(pages)
        if gold:
            coverage.append(len(pages & gold) / len(gold))
    return {
        "judgments": dict(counts),
        "answerable": len(coverage),
        "required_pages": total,
        "cited_pages": cited,
        "relevant_citations": covered,
        "page_precision": covered / cited if cited else None,
        "micro_coverage": covered / total if total else None,
        "macro_coverage": mean(coverage) if coverage else None,
        "complete_page_sets": coverage.count(1),
    }


def reviewed() -> dict:
    labels = (ROOT / "v1/questions.jsonl").read_text(encoding="utf-8").splitlines()
    gold = {q["id"]: set(q["pages"]) for q in map(json.loads, labels)}
    audit = json.loads((ROOT / "answer-audit.json").read_text(encoding="utf-8"))
    return score(audit["rows"], gold)


if __name__ == "__main__":
    print(json.dumps(reviewed(), indent=2))
