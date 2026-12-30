"""Explicitly enabled, loopback-only model inference. Never pull models."""

from time import monotonic

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from document_intelligence.config import Settings

EMBED = "all-minilm:latest"
VISION = "qwen3-vl:2b-instruct"


class ModelError(Exception):
    """A public error code with no prompt, response or document information."""


class Vectors(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    embeddings: list[list[float]] = Field(min_length=1)


class LocalModels:
    def __init__(self, timeout: int = 90) -> None:
        if not Settings().local_models:
            raise ModelError("local_models_disabled")
        self.deadline = monotonic() + timeout
        self.tokens = 0
        self.digests: dict[str, str] = {}

    def call(self, path: str, body: dict | None = None) -> dict:
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise ModelError("model_timeout")
        try:
            with httpx.Client(
                base_url="http://127.0.0.1:11434/api/",
                trust_env=False,
                timeout=httpx.Timeout(remaining, connect=2),
            ) as client:
                response = client.get(path) if body is None else client.post(path, json=body)
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as exc:
            raise ModelError("model_timeout") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelError("local_model_unavailable") from exc
        if not isinstance(data, dict):
            raise ModelError("invalid_model_response")
        for key in ("prompt_eval_count", "eval_count"):
            if isinstance(data.get(key), int):
                self.tokens += data[key]
        return data

    def digest(self, name: str) -> str:
        if name not in self.digests:
            for model in self.call("tags").get("models", []):
                if model.get("name") == name and model.get("digest"):
                    self.digests[name] = model["digest"]
                    break
            else:
                raise ModelError("local_model_missing")
        return self.digests[name]

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.digest(EMBED)
        if len(texts) > 128:
            raise ModelError("embedding_limit")
        values = []
        for i in range(0, len(texts), 16):
            batch = texts[i : i + 16]
            data = self.call("embed", {"model": EMBED, "input": batch, "truncate": True})
            try:
                vectors = Vectors.model_validate(data).embeddings
            except ValidationError as exc:
                raise ModelError("invalid_model_response") from exc
            if len(vectors) != len(batch) or any(len(v) != 384 for v in vectors):
                raise ModelError("invalid_model_response")
            values.extend(vectors)
        return values
