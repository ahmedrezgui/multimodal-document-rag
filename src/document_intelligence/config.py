"""Process configuration shared by application entry points."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

type Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Validate deployment settings once on startup."""

    model_config = SettingsConfigDict(env_prefix="DI_", frozen=True)

    environment: Environment = "development"
    storage_dir: Path = Field(default_factory=lambda: Path.home() / ".folio")
    local_models: bool = False
