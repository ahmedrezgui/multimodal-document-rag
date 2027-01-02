import subprocess
import sys


def test_recompute_development_snapshot() -> None:
    subprocess.run([sys.executable, "scripts/development.py", "--verify"], check=True)
