"""Concrete providers: Claude Haiku (Anthropic API) and Gemma 4 31B IT.

Configuration is read from environment variables only; keys are never logged
or written into reports.

Haiku
  ANTHROPIC_API_KEY        required
  TRACE_HAIKU_MODEL        default "claude-haiku-4-5"

Gemma (any OpenAI-compatible chat-completions server)
  TRACE_GEMMA_PRESET       vllm (default) | ollama | openrouter | google | custom
  TRACE_GEMMA_BASE_URL     overrides the preset base URL (…/v1)
  TRACE_GEMMA_MODEL        overrides the preset model name
  TRACE_GEMMA_API_KEY      bearer token if the server needs one
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from .base import HTTPStatusError, LLMError, Provider, extract_json

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
HAIKU_DEFAULT = "claude-haiku-4-5"

GEMMA_PRESETS = {
    # served model names must match what the server reports at /v1/models
    "vllm": ("http://127.0.0.1:8000/v1", "google/gemma-4-31B-it"),
    "ollama": ("http://127.0.0.1:11434/v1", "gemma4:31b"),
    "openrouter": ("https://openrouter.ai/api/v1", "google/gemma-4-31b-it"),
    "google": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemma-4-31b-it"),
    "custom": ("http://127.0.0.1:8000/v1", "google/gemma-4-31B-it"),
}


@dataclass
class Haiku(Provider):
    name: str = "anthropic"
    model: str = field(default_factory=lambda: os.environ.get("TRACE_HAIKU_MODEL", HAIKU_DEFAULT))
    api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""), repr=False)
    max_tokens: int = 2048

    def __post_init__(self) -> None:
        if not self.api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        if not self.model.startswith("claude-") or "haiku" not in self.model.split("-"):
            raise LLMError("TRACE_HAIKU_MODEL must identify Claude Haiku")

    def _complete(self, system, user, schema, schema_name):
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": 0,
            "system": system,
            "messages": [{"role": "user", "content": user}],
            "tools": [
                {
                    "name": "submit",
                    "description": f"Return the {schema_name} record.",
                    "input_schema": schema,
                    "strict": True,
                }
            ],
            "tool_choice": {"type": "tool", "name": "submit"},
        }
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        result = self._post(ANTHROPIC_URL, payload, headers)
        usage = result.get("usage", {})
        for block in result.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == "submit":
                return block["input"], usage
        raise ValueError(f"no tool_use block (stop_reason={result.get('stop_reason')})")


@dataclass
class Gemma(Provider):
    name: str = "gemma"
    preset: str = field(default_factory=lambda: os.environ.get("TRACE_GEMMA_PRESET", "vllm"))
    base_url: str = ""
    model: str = ""
    api_key: str = field(default_factory=lambda: os.environ.get("TRACE_GEMMA_API_KEY", ""), repr=False)
    max_tokens: int = 2048
    # strategies tried in order until one works; the working one is remembered
    modes: list[str] = field(default_factory=lambda: ["json_schema", "json_object", "prompt"])

    def __post_init__(self) -> None:
        if self.preset not in GEMMA_PRESETS:
            raise LLMError(f"unknown TRACE_GEMMA_PRESET {self.preset!r}")
        url, model = GEMMA_PRESETS[self.preset]
        self.base_url = (self.base_url or os.environ.get("TRACE_GEMMA_BASE_URL") or url).rstrip("/")
        self.model = self.model or os.environ.get("TRACE_GEMMA_MODEL") or model
        if not re.search(r"gemma[-_]?4[-_:]31b(?:$|[-_:])", self.model, re.IGNORECASE):
            raise LLMError(f"model {self.model!r} does not look like Gemma 4 31B")

    def describe(self) -> dict:
        return {"provider": self.name, "model": self.model, "preset": self.preset, "base_url": self.base_url}

    def _complete(self, system, user, schema, schema_name):
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        last: Exception | None = None
        for mode in list(self.modes):
            payload = {
                "model": self.model,
                "temperature": 0,
                "max_tokens": self.max_tokens,
                "messages": [
                    {"role": "system", "content": system + _schema_hint(schema, mode)},
                    {"role": "user", "content": user},
                ],
            }
            if mode == "json_schema":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": schema_name, "schema": schema, "strict": True},
                }
            elif mode == "json_object":
                payload["response_format"] = {"type": "json_object"}
            try:
                result = self._post(f"{self.base_url}/chat/completions", payload, headers)
            except HTTPStatusError as exc:
                if exc.status in (400, 422) and mode != "prompt":
                    last = exc  # server does not support this response_format
                    self.modes.remove(mode)
                    continue
                raise
            content = result["choices"][0]["message"].get("content") or ""
            return extract_json(content), result.get("usage", {})
        raise LLMError(f"no structured-output mode accepted by server: {last}")


def _schema_hint(schema: dict, mode: str) -> str:
    if mode == "json_schema":
        return ""
    return "\n\nReturn ONLY one JSON object, no prose, matching this JSON Schema:\n" + json.dumps(
        schema, ensure_ascii=False
    )


PROVIDERS = {"haiku": Haiku, "gemma": Gemma}


def build(name: str) -> Provider | None:
    """Return a configured provider, or None for the offline mode."""
    if name in ("offline", "", None):
        return None
    if name not in PROVIDERS:
        raise LLMError(f"unknown provider {name!r}")
    return PROVIDERS[name]()


def status() -> dict[str, dict]:
    """What is configured, without exposing secrets (for the UI sidebar)."""
    out = {}
    for name, cls in PROVIDERS.items():
        try:
            provider = cls()
            out[name] = {"configured": True, **provider.describe()}
        except LLMError as exc:
            out[name] = {"configured": False, "reason": str(exc)}
    return out
