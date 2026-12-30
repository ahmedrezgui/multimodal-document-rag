import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_question_inventory() -> None:
    base = ROOT / "benchmark/v1"
    records = json.loads((base / "corpus.json").read_text(encoding="utf-8"))
    questions = [
        json.loads(line)
        for line in (base / "questions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len({q["id"] for q in questions}) == len(questions) == 10
    assert {r["key"]: r["split"] for r in records} == {"atlas": "development", "orion": "held-out"}
    assert {q["document"] for q in questions} == {r["key"] for r in records}
    for q in questions:
        assert set(q["pages"]) <= {1, 2, 3}
        assert (q["answer"] is None) == (not q["pages"]) == (q["kind"] == "unanswerable")


def test_reproducible_corpus(tmp_path: Path) -> None:
    for folder in ["first", "second"]:
        subprocess.run(
            [
                sys.executable,
                "scripts/build_corpus.py",
                "--output",
                str(tmp_path / folder),
            ],
            cwd=ROOT,
            check=True,
        )
    for name in ["atlas.pdf", "orion.pdf", "manifest.json"]:
        assert (tmp_path / "first" / name).read_bytes() == (tmp_path / "second" / name).read_bytes()
