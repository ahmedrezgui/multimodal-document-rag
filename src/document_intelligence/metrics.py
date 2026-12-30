"""Macro-average these binary page metrics over answerable questions only."""

from math import log2


def page_metrics(ranked: list[int], relevant: set[int], k: int) -> dict[str, float]:
    if not relevant or k < 1:
        raise ValueError("need relevant pages and positive k")
    ranks = [i for i, p in enumerate(list(dict.fromkeys(ranked))[:k], 1) if p in relevant]
    ideal = sum(1 / log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return {
        "recall": len(ranks) / len(relevant),
        "mrr": 1 / ranks[0] if ranks else 0.0,
        "ndcg": sum(1 / log2(i + 1) for i in ranks) / ideal,
    }
