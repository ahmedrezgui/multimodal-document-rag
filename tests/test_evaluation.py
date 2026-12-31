import json
import subprocess
import sys
from pathlib import Path

import pytest


def test_human_review_separates_evidence_overlap_from_correctness() -> None:
    stats = json.loads(subprocess.check_output([sys.executable, "scripts/score_audit.py"]))
    assert stats["judgments"] == {
        "correct": 5,
        "partial": 2,
        "incorrect": 1,
        "appropriate abstention": 2,
    }
    assert stats["page_precision"] == 1
    assert stats["micro_coverage"] == 0.8
    assert stats["macro_coverage"] == 0.875
    assert stats["complete_page_sets"] == 6


@pytest.mark.parametrize(
    ("args", "keys", "count"),
    [([], {"atlas"}, 5), (["--split", "probes"], {"delta"}, 2)],
)
def test_offline_evaluation_isolates_held_out(
    args: list[str], keys: set[str], count: int, tmp_path: Path
) -> None:
    report = tmp_path / "run.json"
    subprocess.run(
        [sys.executable, "scripts/evaluate.py", *args, "--output", str(report)],
        cwd=Path(__file__).resolve().parents[1],
        check=True,
    )
    result = json.loads(report.read_text(encoding="utf-8"))
    assert {doc["key"] for doc in result["corpus"]["documents"]} == keys
    assert len(result["rows"]) == count
    assert result["methods"] == ["bm25"]
    assert all(r["method"] == "bm25" and r["split"] != "held-out" for r in result["rows"])
    assert result["summary"][0]["queries"] == count
    assert not result["model_digests"]


def test_evaluation_suites_are_exclusive() -> None:
    proc = subprocess.run(
        [sys.executable, "scripts/evaluate.py", "--full", "--text"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "--text" in proc.stderr and "--full" in proc.stderr


def test_offline_evaluation(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    subprocess.run(
        [sys.executable, "scripts/evaluate.py", "--split", "all", "--output", str(output)],
        check=True,
    )
    report = json.loads(output.read_text(encoding="utf-8"))
    assert not report["model_digests"]
    assert len(report["rows"]) == 10
    assert [s["answerable"] for s in report["summary"]] == [4, 4]
    for row in report["rows"]:
        if not row["gold"]:
            assert "recall1" not in row
            assert "complete2" not in row
        else:
            assert row["complete2"] == (row["recall2"] == 1)
        assert set(row["cited"]) <= set(row["pages"])


@pytest.mark.parametrize(
    ("split", "missing"), [("energy-dev", "sdes.pdf"), ("energy-test", "fit.pdf")]
)
def test_missing_energy_input_is_explicit(tmp_path: Path, split: str, missing: str) -> None:
    output = tmp_path / "run.json"
    proc = subprocess.run(
        [
            sys.executable,
            "scripts/evaluate.py",
            "--split",
            split,
            "--energy-dir",
            str(tmp_path),
            "--output",
            str(output),
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0 and missing in proc.stderr
    assert not output.exists()
