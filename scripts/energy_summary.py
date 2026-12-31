"""Check completed v3 text runs and export the dashboard data without document content."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from document_intelligence.energy import sources
from document_intelligence.metrics import page_metrics

ROOT = Path(__file__).resolve().parents[1]
METHODS = ["bm25", "dense", "hybrid", "reranked"]


def summarize(folder: Path) -> tuple[dict, list[dict]]:
    manifest = ROOT / "benchmark/v3/sources.json"
    docs = sources(manifest)
    expected = {q["id"]: (doc, q) for doc in docs for q in doc.questions(manifest.parent)}
    seen = set()
    snapshot = {}
    counts = {}
    rankings = []
    for name, split in [("dev", "development"), ("test", "held-out")]:
        report = json.loads((folder / f"energy-{name}.json").read_text(encoding="utf-8"))
        if (
            report["manifest_sha256"] != sha256(manifest.read_bytes()).hexdigest()
            or report["methods"] != METHODS
            or report["top_k"] != 2
            or report["corpus"]["corpus"] != "energy-v3"
        ):
            raise ValueError("Run configuration or source mismatch")
        snapshot[name] = {
            k: report[k]
            for k in (
                "commit",
                "utc",
                "os",
                "python",
                "versions",
                "manifest_sha256",
                "seed",
                "methods",
                "top_k",
                "chunk_chars",
                "model_digests",
                "builds",
                "ollama",
                "summary",
            )
        }
        snapshot[name]["ingestion_ms"] = {
            d["key"]: d["ingestion_ms"] for d in report["corpus"]["documents"]
        }
        for row in report["rows"]:
            doc, q = expected[row["id"]]
            method = row["method"]
            key = (q["id"], method)
            pages = row["pages"]
            if (
                doc.split != split
                or row["document"] != doc.key
                or row["split"] != split
                or row["query_language"] != doc.language
                or method not in METHODS
                or row["gold"] != q["pages"]
                or row["kind"] != q["kind"]
                or key in seen
                or len(pages) > 2
                or len(set(pages)) != len(pages)
                or any(type(page) is not int or not 1 <= page <= doc.pages for page in pages)
            ):
                raise ValueError("Unexpected ranking or duplicate trial")
            seen.add(key)
            rankings.append(
                {
                    k: row[k]
                    for k in (
                        "id",
                        "method",
                        "pages",
                        "retrieval_ms",
                        "parent_rss_bytes",
                        "retrieval_tokens",
                    )
                    if k in row
                }
            )
            if q["pages"]:
                complete = page_metrics(pages, set(q["pages"]), 2)["recall"] == 1
                if row["complete2"] != complete:
                    raise ValueError("Incorrect page coverage")
                bucket = counts.setdefault((doc.language, q["kind"]), {m: 0 for m in METHODS})
                bucket[method] += int(complete)
    if len(seen) != len(expected) * len(METHODS):
        raise ValueError("Missing trials")
    for field in (
        "commit",
        "python",
        "versions",
        "model_digests",
        "ollama",
        "chunk_chars",
        "seed",
        "os",
    ):
        if snapshot["dev"][field] != snapshot["test"][field]:
            raise ValueError(f"Inconsistent {field} between splits")
    snapshot["coverage"] = [
        {
            "language": language,
            "kind": kind,
            "total": sum(
                d.language == language and q["kind"] == kind for d, q in expected.values()
            ),
            "results": [{"method": m, "complete": n} for m, n in values.items()],
        }
        for (language, kind), values in sorted(counts.items())
    ]
    return snapshot, rankings


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=ROOT / "reports/generated")
    folder = cli.parse_args().folder
    snapshot, rankings = summarize(folder)
    (folder / "energy.json").write_text(
        json.dumps(snapshot, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (folder / "energy-rankings.jsonl").write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rankings),
        encoding="utf-8",
        newline="\n",
    )
