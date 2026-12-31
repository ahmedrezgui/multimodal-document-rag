import json
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import mean, median

import pytest

from document_intelligence.benchmark import parallel_questions
from document_intelligence.metrics import page_metrics

ROOT = Path(__file__).resolve().parents[1]


def groups() -> list[dict]:
    labels = ROOT / "benchmark/v2/questions.jsonl"
    return [json.loads(s) for s in labels.read_text(encoding="utf-8").splitlines()]


def test_parallel_questions_share_pages() -> None:
    source = json.loads((ROOT / "benchmark/v2/source.json").read_text(encoding="utf-8"))
    assert source["sha256"] == "088b4d7d776abf443cb050c31875221aa5fc7f0533470b33e035c249cf240007"
    labels = (ROOT / "benchmark/v2/questions.jsonl").read_bytes()
    assert sha256(labels).hexdigest() == source["reviewed_labels_sha256"]
    assert (
        source["reviewed_labels_sha256"]
        == "cfea1bb1e6a4d476702b0b7d722ee5da34f6562809f1fe158c853f4506774b12"
    )
    rows = parallel_questions(groups(), source["key"], source["pages"])
    assert len({q["id"] for q in rows}) == 30
    assert Counter(q["language"] for q in rows) == {"en": 10, "fr": 10, "ar": 10}
    assert len([q for q in rows if q["pages"]]) == 24
    for group in groups():
        translations = [q for q in rows if q["group"] == group["id"]]
        assert len(translations) == 3
        assert all(q["pages"] == group["pages"] for q in translations)


@pytest.mark.parametrize(
    "change",
    [
        {"questions": {"en": "Missing translations?"}},
        {"id": "other-test"},
        {"pages": [6]},
        {"pages": [1, 1]},
        {"answer": None},
        {"kind": "cross-page"},
        {"kind": "unanswerable"},
    ],
)
def test_bad_groups_fail_before_scoring(change: dict) -> None:
    with pytest.raises(ValueError):
        parallel_questions([groups()[0] | change], "uno", 5)


def test_revision_check_precedes_parsing(tmp_path: Path) -> None:
    pdf = tmp_path / "wrong.pdf"
    size = json.loads((ROOT / "benchmark/v2/source.json").read_text())["bytes"]
    pdf.write_bytes(bytes(size))
    report = tmp_path / "report.json"
    proc = subprocess.run(
        [
            sys.executable,
            "scripts/evaluate.py",
            "--split",
            "hardware",
            "--hardware-pdf",
            str(pdf),
            "--output",
            str(report),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "Unexpected hardware PDF revision" in proc.stderr
    assert not report.exists()


def test_hardware_dashboard_matches_recorded_rankings() -> None:
    data = json.loads((ROOT / "dashboard/src/hardware.json").read_text(encoding="utf-8"))
    raw = (ROOT / "benchmark/v2/rankings.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(line) for line in raw.splitlines()]
    assert data["corpus"]["review"] == "human-reviewed"
    assert (
        data["labels_sha256"]
        == sha256((ROOT / "benchmark/v2/questions.jsonl").read_bytes()).hexdigest()
    )
    gold = {g["id"]: set(g["pages"]) for g in groups()}
    combinations = {(method, lang) for method in data["methods"] for lang in ["ar", "en", "fr"]}
    assert len(data["summary"]) == len(combinations) == 12
    for summary in data["summary"]:
        pair = summary["method"], summary["query_language"]
        combinations.remove(pair)
        sample = [x for x in rows if (x["method"], x["query_language"]) == pair]
        assert {x["group"] for x in sample} == gold.keys()
        assert len(sample) == summary["queries"] == 10
        times = [x["retrieval_ms"] for x in sample]
        assert median(times) == summary["p50_ms"] and max(times) == summary["p95_ms"]
        scored = [x for x in sample if gold[x["group"]]]
        assert len(scored) == summary["answerable"] == 8
        for metric, k in [("recall", 1), ("recall", 2), ("mrr", 2), ("ndcg", 2)]:
            values = [page_metrics(x["pages"], gold[x["group"]], k)[metric] for x in scored]
            assert round(mean(values), 4) == summary[f"{metric}{k}"]
