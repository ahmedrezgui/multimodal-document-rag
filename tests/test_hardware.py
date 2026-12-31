import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from document_intelligence.benchmark import parallel_questions

ROOT = Path(__file__).resolve().parents[1]


def groups() -> list[dict]:
    labels = ROOT / "benchmark/v2/questions.jsonl"
    return [json.loads(s) for s in labels.read_text(encoding="utf-8").splitlines()]


def test_parallel_questions_share_pages() -> None:
    source = json.loads((ROOT / "benchmark/v2/source.json").read_text(encoding="utf-8"))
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
