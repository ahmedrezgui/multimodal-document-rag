import pytest
from pydantic import ValidationError

from document_intelligence.config import Settings


def test_default_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DI_ENVIRONMENT", raising=False)
    assert Settings().environment == "development"


def test_environment_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DI_ENVIRONMENT", "production")
    assert Settings().environment == "production"


def test_invalid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DI_ENVIRONMENT", "prodution")
    with pytest.raises(ValidationError, match="environment"):
        Settings()
