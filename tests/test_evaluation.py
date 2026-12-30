import json
import subprocess
import sys
from pathlib import Path


def test_offline_evaluation(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    subprocess.run([sys.executable, "scripts/evaluate.py", "--output", str(output)], check=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert not report["model_digests"]
    assert len(report["rows"]) == 10
    assert [s["answerable"] for s in report["summary"]] == [4, 4]
    for row in report["rows"]:
        if not row["gold"]:
            assert "recall1" not in row
        assert set(row["cited"]) <= set(row["pages"])
