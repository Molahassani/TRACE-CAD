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
from ipaddress import ip_address
from urllib.parse import urlsplit

from .base import HTTPStatusError, LLMError, ModelRefusal, ModelTruncation, Provider, extract_json

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
HAIKU_DEFAULT = "claude-haiku-4-5"


def _budget(name: str) -> int:
    raw = os.environ.get(name, "2048")
    if not raw.isdecimal() or int(raw) < 1:
        raise LLMError(f"{name} must be a positive integer")
    return int(raw)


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
    max_tokens: int = field(default_factory=lambda: _budget("TRACE_HAIKU_MAX_TOKENS"))

    def __post_init__(self) -> None:
        if not self.api_key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        if not self.model.startswith("claude-") or "haiku" not in self.model.split("-"):
            raise LLMError("TRACE_HAIKU_MODEL must identify Claude Haiku")

    def _complete(self, system, user, schema, schema_name):
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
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
        if self.model in {"claude-haiku-4-5", "claude-haiku-4-5-latest"} or self.model.startswith("claude-haiku-4-5-"):
            payload["temperature"] = 0
        self._output_mode = "strict_tool"
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        result = self._post(ANTHROPIC_URL, payload, headers)
        if result.get("stop_reason") == "refusal":
            raise ModelRefusal("Claude refused the structured request")
        if result.get("stop_reason") in {"max_tokens", "model_context_window_exceeded", "pause_turn"}:
            raise ModelTruncation("Claude did not finish its structured reply")
        usage = result.get("usage", {})
        blocks = [block for block in result.get("content", []) if block.get("type") == "tool_use"]
        if len(blocks) == 1 and blocks[0].get("name") == "submit":
            return blocks[0]["input"], usage
        raise ValueError(f"no tool_use block (stop_reason={result.get('stop_reason')})")


@dataclass
class Gemma(Provider):
    name: str = "gemma"
    preset: str = field(default_factory=lambda: os.environ.get("TRACE_GEMMA_PRESET", "vllm"))
    base_url: str = ""
    model: str = ""
    api_key: str = field(default_factory=lambda: os.environ.get("TRACE_GEMMA_API_KEY", ""), repr=False)
    max_tokens: int = field(default_factory=lambda: _budget("TRACE_GEMMA_MAX_TOKENS"))
    # strategies tried in order until one works; the working one is remembered
    modes: list[str] = field(default_factory=lambda: ["json_schema"])

    def __post_init__(self) -> None:
        if self.preset not in GEMMA_PRESETS:
            raise LLMError(f"unknown TRACE_GEMMA_PRESET {self.preset!r}")
        url, model = GEMMA_PRESETS[self.preset]
        self.base_url = (self.base_url or os.environ.get("TRACE_GEMMA_BASE_URL") or url).rstrip("/")
        parsed = urlsplit(self.base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise LLMError("TRACE_GEMMA_BASE_URL must be a server URL without credentials or query parameters")
        if parsed.scheme == "http" and parsed.hostname != "localhost":
            try:
                loopback = ip_address(parsed.hostname).is_loopback
            except ValueError:
                loopback = False
            if not loopback:
                raise LLMError("Gemma servers outside loopback require HTTPS")
        self.model = self.model or os.environ.get("TRACE_GEMMA_MODEL") or model
        if not re.search(r"gemma[-_]?4[-_:]31b(?:$|[-_:])", self.model, re.IGNORECASE):
            raise LLMError(f"model {self.model!r} does not look like Gemma 4 31B")
        if os.environ.get("TRACE_GEMMA_ALLOW_DEGRADED") == "1" and self.modes == ["json_schema"]:
            self.modes = ["json_schema", "json_object", "prompt"]

    def describe(self) -> dict:
        return {"provider": self.name, "model": self.model, "preset": self.preset, "base_url": self.base_url}

    def _complete(self, system, user, schema, schema_name):
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        last: Exception | None = None
        for mode in list(self.modes):
            self._output_mode = mode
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
                details = exc.body.casefold()
                unsupported = any(
                    key in details for key in ("response_format", "json_schema", "structured output")
                ) and any(key in details for key in ("unsupported", "not support", "not available", "unknown field"))
                if exc.status in (400, 422) and mode != "prompt" and unsupported and len(self.modes) > 1:
                    last = exc  # server does not support this response_format
                    self._retry_log.append(f"unsupported_{mode}")
                    self.modes.remove(mode)
                    continue
                raise
            choice = result["choices"][0]
            message = choice["message"]
            if message.get("refusal") or choice.get("finish_reason") in {"content_filter", "refusal"}:
                raise ModelRefusal("Gemma refused the structured request")
            if choice.get("finish_reason") in {"length", "max_tokens"}:
                raise ModelTruncation("Gemma did not finish its structured reply")
            content = message.get("content") or ""
            parsed = json.loads(content) if mode == "json_schema" else extract_json(content)
            return parsed, result.get("usage", {})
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
