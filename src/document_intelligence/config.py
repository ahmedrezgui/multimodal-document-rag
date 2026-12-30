"""Process configuration shared by application entry points."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

type Environment = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Validate deployment settings once on startup."""

    model_config = SettingsConfigDict(env_prefix="DI_", frozen=True)

    environment: Environment = "development"
