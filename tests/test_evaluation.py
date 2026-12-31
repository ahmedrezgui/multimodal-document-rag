import json
import subprocess
import sys
from pathlib import Path

import pytest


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
    assert all(r["method"] == "bm25" and r["split"] != "held-out" for r in result["rows"])
    assert result["summary"][0]["queries"] == count
    assert not result["model_digests"]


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
        assert set(row["cited"]) <= set(row["pages"])
