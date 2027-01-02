"""Export reduced development rankings or verify the public snapshot offline."""

import argparse
import json
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import mean, median

from document_intelligence.benchmark import parallel_questions
from document_intelligence.energy import sources
from document_intelligence.metrics import page_metrics

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmark"
OUTPUT = ROOT / "reports/generated"
MULTI = ["bm25", "dense", "hybrid", "qwen", "qwen_hybrid"]
RUNS = {
    "energy-dev-coverage": ["bm25", "lines", "coverage"],
    "energy-dev-listwise": ["bm25", "listwise"],
    "energy-dev-multilingual": MULTI,
    "hardware-multilingual": MULTI,
}


def labels(hardware: bool) -> tuple[dict, dict, str]:
    if hardware:
        source = json.loads((BENCH / "v2/source.json").read_bytes())
        raw = (BENCH / "v2/questions.jsonl").read_bytes()
        digest = sha256(raw).hexdigest()
        if digest != source["reviewed_labels_sha256"]:
            raise ValueError("Hardware labels changed")
        qs = parallel_questions(
            [json.loads(line) for line in raw.splitlines()], "uno", source["pages"]
        )
        return {q["id"]: q for q in qs}, {"uno": source["pages"]}, digest
    manifest = BENCH / "v3/sources.json"
    docs = [d for d in sources(manifest) if d.split == "development"]
    return (
        {q["id"]: q for d in docs for q in d.questions(manifest.parent)},
        {d.key: d.pages for d in docs},
        sha256(manifest.read_bytes()).hexdigest(),
    )


def summarize(name: str, run: dict, rows: list[dict]) -> list[dict]:
    qs, pages, digest = labels(name.startswith("hardware"))
    methods = RUNS[name]
    k = 5 if name.endswith("coverage") else 2
    if run["digest"] != digest or run["methods"] != methods or run["top_k"] != k:
        raise ValueError("Run configuration mismatch")
    expected = {(m, q) for m in methods for q in qs}
    for row in rows:
        key = row["method"], row["id"]
        if key not in expected:
            raise ValueError("Duplicate or unrelated trial")
        expected.remove(key)
        ranked = row["pages"]
        if (
            len(set(ranked)) != len(ranked)
            or len(ranked) > k
            or any(
                type(p) is not int or not 1 <= p <= pages[qs[key[1]]["document"]] for p in ranked
            )
            or row["retrieval_ms"] < 0
        ):
            raise ValueError("Invalid ranking")
    if expected:
        raise ValueError("Incomplete run")
    results = []
    for lang in sorted({q["language"] for q in qs.values()}):
        for method in methods:
            group = [r for r in rows if r["method"] == method and qs[r["id"]]["language"] == lang]
            times = sorted(r["retrieval_ms"] for r in group)
            pairs = [(r["pages"], set(qs[r["id"]]["pages"])) for r in group if qs[r["id"]]["pages"]]
            metrics = [page_metrics(r, g, 2) for r, g in pairs]
            results.append(
                {
                    "language": lang,
                    "method": method,
                    "queries": len(times),
                    "answerable": len(pairs),
                    **{m: round(mean(x[m] for x in metrics), 4) for m in ("recall", "mrr", "ndcg")},
                    "complete": [
                        sum(g.issubset(r[:depth]) for r, g in pairs) for depth in range(1, k + 1)
                    ],
                    "cross": [
                        sum(g.issubset(r[:depth]) for r, g in pairs if len(g) > 1)
                        for depth in range(1, k + 1)
                    ],
                    "cross_total": sum(len(g) > 1 for _, g in pairs),
                    "median": median(times),
                    "p95": times[ceil(0.95 * len(times)) - 1],
                }
            )
    return results


def export() -> None:
    catalog = {}
    trials = []
    for name in RUNS:
        data = json.loads((OUTPUT / f"{name}.json").read_bytes())
        qs, _, _ = labels(name.startswith("hardware"))
        run = {
            k: data[k]
            for k in (
                "commit",
                "utc",
                "os",
                "python",
                "versions",
                "methods",
                "top_k",
                "seed",
                "chunk_chars",
                "model_digests",
                "ollama",
                "builds",
            )
            if k in data
        }
        run["digest"] = data.get("manifest_sha256", data.get("labels_sha256"))
        run["ingestion_ms"] = {d["key"]: d["ingestion_ms"] for d in data["corpus"]["documents"]}
        rows = []
        for row in data["rows"]:
            q = qs[row["id"]]
            if (
                row["split"] != "development"
                or row["gold"] != q["pages"]
                or row["document"] != q["document"]
                or row["query_language"] != q["language"]
            ):
                raise ValueError("Scope mismatch")
            rows.append(
                {
                    "run": name,
                    **{
                        k: row[k]
                        for k in (
                            "id",
                            "method",
                            "pages",
                            "retrieval_ms",
                            "retrieval_tokens",
                            "parent_rss_bytes",
                        )
                        if k in row
                    },
                }
            )
        run["summary"] = summarize(name, run, rows)
        catalog[name] = run
        trials.extend(rows)
    (OUTPUT / "development.json").write_text(
        json.dumps(catalog, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    (OUTPUT / "trials.jsonl").write_text(
        "".join(json.dumps(t, separators=(",", ":")) + "\n" for t in trials),
        encoding="utf8",
        newline="\n",
    )


def verify() -> None:
    catalog = json.loads((ROOT / "dashboard/src/development.json").read_bytes())
    trials = [json.loads(line) for line in (BENCH / "trials.jsonl").read_bytes().splitlines()]
    if set(catalog) != set(RUNS) or len(trials) != 650:
        raise ValueError("Unexpected trial count")
    for name, run in catalog.items():
        rows = [r for r in trials if r["run"] == name]
        if summarize(name, run, rows) != run["summary"]:
            raise ValueError("Displayed metrics differ from rankings")
        print(name, len(rows), "verified")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    if cli.parse_args().verify:
        verify()
    else:
        export()
