"""Recalculate all displayed v3 metrics from the public page rankings, offline."""

import json
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import mean, median

from document_intelligence.energy import sources
from document_intelligence.metrics import page_metrics

ROOT = Path(__file__).resolve().parents[1]
V3 = ROOT / "benchmark/v3"


def test_recorded_energy_results() -> None:
    manifest = V3 / "sources.json"
    docs = sources(manifest)
    questions = {q["id"]: (doc, q) for doc in docs for q in doc.questions(V3)}
    snapshot = json.loads((ROOT / "dashboard/src/energy.json").read_bytes())
    runs = [json.loads(line) for line in (V3 / "rankings.jsonl").read_bytes().splitlines()]
    methods = ["bm25", "dense", "hybrid", "reranked"]
    trials = {(row["id"], row["method"]) for row in runs}
    assert len(trials) == len(runs) == 360
    assert trials == {(key, m) for key in questions for m in methods}
    assert snapshot["test"]["commit"] == snapshot["dev"]["commit"]
    assert snapshot["test"]["model_digests"] == snapshot["dev"]["model_digests"]
    by_kind = {}
    for row in runs:
        doc, q = questions[row["id"]]
        pages = row["pages"]
        assert len(set(pages)) == len(pages) <= 2
        assert all(1 <= p <= doc.pages for p in pages)
        assert row["retrieval_ms"] >= 0
        if q["pages"]:
            covered = set(q["pages"]).issubset(pages)
            by_kind.setdefault((doc.language, q["kind"], row["method"]), []).append(covered)
    for key, split in [("dev", "development"), ("test", "held-out")]:
        batch = snapshot[key]
        assert batch["manifest_sha256"] == sha256(manifest.read_bytes()).hexdigest()
        pairs = {(d.language, m) for d in docs if d.split == split for m in methods}
        for summary in batch["summary"]:
            assert summary["split"] == split
            language = summary["query_language"]
            pairs.remove((language, summary["method"]))
            subset = [
                r
                for r in runs
                if r["method"] == summary["method"] and questions[r["id"]][0].language == language
            ]
            times = sorted(r["retrieval_ms"] for r in subset)
            assert len(times) == summary["queries"]
            assert median(times) == summary["p50_ms"]
            assert times[ceil(0.95 * len(times)) - 1] == summary["p95_ms"]
            scored = [
                (r["pages"], set(questions[r["id"]][1]["pages"]))
                for r in subset
                if questions[r["id"]][1]["pages"]
            ]
            assert len(scored) == summary["answerable"]
            assert (
                round(mean(gold.issubset(pages) for pages, gold in scored), 4)
                == summary["complete2"]
            )
            for metric, k in [("recall", 1), ("recall", 2), ("mrr", 2), ("ndcg", 2)]:
                values = [page_metrics(pages, gold, k)[metric] for pages, gold in scored]
                assert round(mean(values), 4) == summary[f"{metric}{k}"]
        assert not pairs
    for group in snapshot["coverage"]:
        for entry in group["results"]:
            complete = by_kind.pop((group["language"], group["kind"], entry["method"]))
            assert (len(complete), sum(complete)) == (group["total"], entry["complete"])
    assert not by_kind
