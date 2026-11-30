"""Provider-independent structured calls with validation and one repair turn."""

from __future__ import annotations

import hashlib
import json
import random
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, TypeVar
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, ValidationError

from .schema import strict_schema

T = TypeVar("T", bound=BaseModel)
Transport = Callable[[str, dict, dict, float], dict]
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}


class LLMError(RuntimeError):
    """The model could not produce a valid structured answer."""


class ModelRefusal(LLMError):
    pass


class ModelTruncation(LLMError):
    pass


class ModelTimeout(LLMError):
    pass


class HTTPStatusError(LLMError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}")
        self.status = status
        self.body = body


def http_post(url: str, payload: dict, headers: dict, timeout: float) -> dict:
    request = Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read(8_000_000))
    except HTTPError as exc:
        body = exc.read(4000).decode("utf-8", "replace")
        raise HTTPStatusError(exc.code, body) from None


@dataclass
class CallRecord:
    role: str
    attempts: int
    ok: bool
    latency_ms: int
    usage: dict = field(default_factory=dict)
    error: str | None = None
    model_id: str = ""
    schema_version: str = ""
    output_mode: str | None = None
    network_attempts: int = 0
    retries: list[str] = field(default_factory=list)


@dataclass
class Provider:
    """Base class. Subclasses implement `_complete` returning a JSON object."""

    name: str = "base"
    model: str = ""
    timeout: float = 60.0
    max_network_retries: int = 3
    transport: Transport = http_post
    log: list[CallRecord] = field(default_factory=list)
    _request_count: int = field(default=0, init=False, repr=False)
    _retry_log: list[str] = field(default_factory=list, init=False, repr=False)
    _output_mode: str | None = field(default=None, init=False, repr=False)

    def _complete(self, system: str, user: str, schema: dict, schema_name: str) -> tuple[dict, dict]:
        raise NotImplementedError

    def describe(self) -> dict:
        return {"provider": self.name, "model": self.model}

    # ------------------------------------------------------------------
    def _post(self, url: str, payload: dict, headers: dict) -> dict:
        delay = 1.0
        for attempt in range(self.max_network_retries + 1):
            self._request_count += 1
            try:
                return self.transport(url, payload, headers, self.timeout)
            except HTTPStatusError as exc:
                if exc.status not in RETRY_STATUS or attempt == self.max_network_retries:
                    raise
                self._retry_log.append(f"http_{exc.status}")
            except (URLError, TimeoutError, ConnectionError) as exc:
                timed_out = isinstance(getattr(exc, "reason", exc), TimeoutError)
                if attempt == self.max_network_retries:
                    if timed_out:
                        raise ModelTimeout("Model transport timed out") from None
                    raise LLMError("Model transport unavailable") from None
                self._retry_log.append("timeout" if timed_out else "network_error")
            time.sleep(delay + random.random() * 0.25)
            delay *= 2
        raise LLMError("unreachable")

    def structured(self, role: str, system: str, payload: Any, model_cls: type[T]) -> T:
        """Call the model and return a validated `model_cls` instance.

        One repair turn is allowed: if the output fails validation the error is
        sent back and the model is asked to correct it.
        """
        schema = strict_schema(model_cls)
        version = hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest()[:16]
        user = json.dumps(payload, ensure_ascii=False)
        started = time.perf_counter()
        usage: dict = {}
        self._request_count = 0
        self._retry_log = []
        self._output_mode = None

        def record(attempt, ok, error=None):
            self.log.append(
                CallRecord(
                    role,
                    attempt,
                    ok,
                    _ms(started),
                    usage,
                    error,
                    self.model,
                    version,
                    self._output_mode,
                    self._request_count,
                    list(self._retry_log),
                )
            )

        for attempt in (1, 2):
            try:
                raw, usage = self._complete(system, user, schema, model_cls.__name__)
                result = model_cls.model_validate(raw, strict=True)
                record(attempt, True)
                return result
            except LLMError as exc:
                record(attempt, False, f"http_{exc.status}" if isinstance(exc, HTTPStatusError) else type(exc).__name__)
                raise
            except (ValidationError, ValueError, KeyError, TypeError) as exc:
                error = type(exc).__name__
                user = (
                    json.dumps(payload, ensure_ascii=False)
                    + "\n\nYour previous output was invalid: "
                    + error
                    + "\nReturn a corrected object that matches the schema exactly."
                )
        record(2, False, error)
        raise LLMError(f"{role}: invalid structured output after repair ({error})")


def _ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def extract_json(text: str) -> dict:
    """Parse the first complete JSON object in text (tolerates thinking/fences)."""
    for marker in ("</think>", "<channel|>", "<|channel|>final<|message|>"):
        if marker in text:
            text = text.rsplit(marker, 1)[-1]
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{") :] if "{" in text else text
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object in model output")
    depth, in_string, escape = 0, False, False
    for i, ch in enumerate(text[start:], start):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : i + 1])
    raise ValueError("unterminated JSON object in model output")
