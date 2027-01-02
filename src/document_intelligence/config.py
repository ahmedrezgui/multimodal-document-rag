"""Process configuration shared by application entry points."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

type Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Validate deployment settings once on startup."""

    model_config = SettingsConfigDict(env_prefix="DI_", frozen=True, hide_input_in_errors=True)

    environment: Environment = "development"
    storage_dir: Path = Field(default_factory=lambda: Path.home() / ".folio")
    local_models: bool = False
    read_only: bool = False
    workspace_password: SecretStr | None = None

    @field_validator("workspace_password")
    @classmethod
    def check_password(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            raw = value.get_secret_value()
            if (
                not 16 <= len(raw) <= 128
                or not raw.isascii()
                or not raw.isprintable()
                or not raw.strip()
            ):
                raise ValueError("Use 16 to 128 printable ASCII characters")
        return value
