import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def corpus(tmp_path_factory: pytest.TempPathFactory) -> Path:
    target = tmp_path_factory.mktemp("corpus")
    subprocess.run(
        [sys.executable, "scripts/build_corpus.py", "--output", str(target)],
        cwd=Path(__file__).resolve().parents[1],
        check=True,
    )
    return target
