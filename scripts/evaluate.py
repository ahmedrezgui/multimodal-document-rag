"""Evaluate one isolated benchmark in temporary storage, optionally with local models."""

import argparse
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from math import ceil
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil

from document_intelligence.answers import Extract, LocalGenerator, answer
from document_intelligence.benchmark import parallel_questions
from document_intelligence.local import LocalModels
from document_intelligence.metrics import page_metrics
from document_intelligence.registry import Registry
from document_intelligence.search import MODES, Search

ROOT = Path(__file__).resolve().parents[1]


def elapsed(start: float) -> float:
    return round((perf_counter() - start) * 1000, 4)


def aggregate(rows: list[dict]) -> list[dict]:
    result = []
    groups = {}
    for row in rows:
        key = row["method"], row["split"], row["query_language"]
        groups.setdefault(key, []).append(row)
    for (method, split, language), subset in groups.items():
        scored = [r for r in subset if r["gold"]]
        if not scored:
            continue
        times = sorted(r["retrieval_ms"] for r in subset)
        metrics = {
            name: round(mean(r[name] for r in scored), 4)
            for name in ("recall1", "recall2", "mrr2", "ndcg2")
        }
        result.append(
            {
                "method": method,
                "split": split,
                "query_language": language,
                "answerable": len(scored),
                "queries": len(subset),
                **metrics,
                "p50_ms": median(times),
                "p95_ms": times[ceil(len(times) * 0.95) - 1],
            }
        )
    return result


def prepare(folder: Path, split: str, hardware_pdf: Path) -> tuple[dict, Path, list[dict]]:
    if split == "hardware":
        source = json.loads((ROOT / "benchmark/v2/source.json").read_text(encoding="utf-8"))
        labels = ROOT / "benchmark/v2/questions.jsonl"
        if not hardware_pdf.is_file():
            raise SystemExit("Missing hardware PDF. See benchmark/v2/README.md for setup.")
        with hardware_pdf.open("rb") as stream:
            data = stream.read(source["bytes"] + 1)
        if len(data) != source["bytes"] or sha256(data).hexdigest() != source["sha256"]:
            raise SystemExit("Unexpected hardware PDF revision. Check the source manifest.")
        source["file"] = "uno.pdf"
        (folder / source["file"]).write_bytes(data)
        if sha256(labels.read_bytes()).hexdigest() != source["reviewed_labels_sha256"]:
            raise SystemExit("Hardware labels differ from the reviewed revision.")
        metadata = {"corpus": "hardware-v2", "review": "human-reviewed", "documents": [source]}
        groups = [json.loads(s) for s in labels.read_text(encoding="utf-8").splitlines()]
        return metadata, labels, parallel_questions(groups, source["key"], source["pages"])

    subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_corpus.py"), "--output", str(folder)], check=True
    )
    metadata = json.loads((folder / "manifest.json").read_text())
    labels = ROOT / "benchmark/v1/questions.jsonl"
    if split == "probes":
        labels = ROOT / "benchmark/probes.jsonl"
        path = folder / "delta-smoke.pdf"
        metadata = {
            "corpus": "delta-probes",
            "documents": [
                {
                    "key": "delta",
                    "file": path.name,
                    "split": split,
                    "language": "en",
                    "sha256": sha256(path.read_bytes()).hexdigest(),
                }
            ],
        }
    elif split != "all":
        metadata["documents"] = [d for d in metadata["documents"] if d["split"] == split]
    questions = [json.loads(s) for s in labels.read_text(encoding="utf-8").splitlines()]
    return metadata, labels, questions


def run(
    output: Path, methods: tuple[str, ...], folder: Path, split: str, hardware_pdf: Path
) -> None:
    metadata, labels, questions = prepare(folder, split, hardware_pdf)
    store = Registry(folder)
    ids = {}
    for src in metadata["documents"]:
        start = perf_counter()
        summary = store.add((folder / src["file"]).read_bytes(), src["file"])
        src["ingestion_ms"] = elapsed(start)
        assert summary.id == "doc_" + src["sha256"]
        if "pages" in src and summary.pages != src["pages"]:
            raise ValueError("Unexpected physical page count")
        ids[src["key"]] = summary.id
    rows = []
    report = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if (ROOT / ".git").exists()
        else None,
        "utc": datetime.now(UTC).isoformat(),
        "os": platform.system(),
        "python": platform.python_version(),
        "versions": {
            p: version(p) for p in ("pypdf", "pypdfium2", "pillow", "document-intelligence")
        },
        "corpus": metadata,
        "labels_sha256": sha256(labels.read_bytes()).hexdigest(),
        "seed": 42,
        "methods": methods,
        "top_k": 2,
        "chunk_chars": 800,
        "model_digests": {},
        "builds": [],
        "rows": rows,
    }
    if any(method != "bm25" for method in methods):
        report["ollama"] = LocalModels().call("version")["version"]
    output.parent.mkdir(parents=True, exist_ok=True)
    for mode in methods:
        for src in metadata["documents"]:
            doc_id = ids[src["key"]]
            start = perf_counter()
            search = Search(store, doc_id, mode)
            report["builds"].append(
                {
                    "document": src["key"],
                    "mode": mode,
                    "ms": elapsed(start),
                    "tokens": search.models.tokens if search.models else 0,
                }
            )
            if search.models:
                report["model_digests"].update(search.models.digests)
            for q in questions:
                if q["document"] != src["key"]:
                    continue
                if search.models:
                    search.models = LocalModels()
                start = perf_counter()
                hits = search.query(q["question"], 2)
                pages = [h.page for h in hits]
                row = {
                    "id": q["id"],
                    "split": src["split"],
                    "query_language": q.get("language", src["language"]),
                    "group": q.get("group", q["id"]),
                    "kind": q["kind"],
                    "method": mode,
                    "pages": pages,
                    "gold": q["pages"],
                    "retrieval_ms": elapsed(start),
                }
                if search.models:
                    row["retrieval_tokens"] = search.models.tokens
                    report["model_digests"].update(search.models.digests)
                if q["pages"]:
                    gold = set(q["pages"])
                    metrics = page_metrics(pages, gold, 2)
                    row.update(
                        recall1=page_metrics(pages, gold, 1)["recall"],
                        **{k + "2": v for k, v in metrics.items()},
                    )
                if split != "hardware" and mode in {"bm25", "visual"}:
                    start = perf_counter()
                    models = LocalModels() if mode == "visual" else None
                    generator = LocalGenerator(models, store, doc_id) if models else Extract()
                    response = answer(q["question"], hits, generator)
                    row.update(
                        answer=response.text,
                        status=response.status,
                        cited=[h.page for h in hits if h.id in response.citations],
                        reference=q["answer"],
                        generation_ms=elapsed(start),
                        generation_tokens=models.tokens if models else 0,
                    )
                row["parent_rss_bytes"] = psutil.Process().memory_info().rss
                rows.append(row)
                print(mode, q["id"], pages, row.get("status", ""), flush=True)
                report["summary"] = aggregate(rows)
                output.write_text(
                    json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    suites = cli.add_mutually_exclusive_group()
    suites.add_argument("--full", action="store_true", help="Compare all local retrieval methods")
    suites.add_argument("--text", action="store_true", help="Compare BM25 and MiniLM methods only")
    cli.add_argument(
        "--split",
        choices=["development", "held-out", "all", "probes", "hardware"],
        default="development",
        help="Default to development. Probes and hardware are separate from v1.",
    )
    cli.add_argument("--hardware-pdf", type=Path, default=ROOT / "data/hardware-v2/uno.pdf")
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    destination = args.output or ROOT / "reports/generated" / f"{args.split}.json"
    methods = ("bm25",)
    if args.text:
        methods = ("bm25", "dense", "hybrid", "reranked")
    elif args.full:
        methods = MODES
    with TemporaryDirectory() as temp:
        run(destination, methods, Path(temp), args.split, args.hardware_pdf)
