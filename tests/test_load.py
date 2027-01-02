import json
import subprocess
import sys


def test_isolated_admission_and_claim_regression() -> None:
    result = json.loads(
        subprocess.check_output([sys.executable, "scripts/load_check.py", "--rounds", "2"])
    )
    assert result["negative"] == "insufficient"
    serial, concurrent = result["batches"]
    assert serial["success"] == 2 and not serial["busy"]
    assert concurrent["success"] == 2 and concurrent["busy"] == 6
