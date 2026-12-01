"""Polite HTTP client for the crawler: caching, pacing, retries, size limits.

* Per-host minimum interval (NCBI allows 3 req/s without a key, 10 with one).
* Retries on 429/5xx with exponential backoff, honouring short Retry-After.
* SQLite cache keyed by URL with secrets redacted, so re-runs are cheap and
  reproducible, and so keys never land on disk.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from .. import __version__

USER_AGENT = f"TRACE-CAD/{__version__} (research evidence discovery; +https://github.com/)"
SECRET_PARAMS = {"api_key", "apikey", "key", "token", "x-api-key", "email", "mailto"}
HOST_INTERVAL = {
    "eutils.ncbi.nlm.nih.gov": 0.34,
    "api.semanticscholar.org": 1.05,
    "api.crossref.org": 0.1,
    "api.openalex.org": 0.12,
    "www.ebi.ac.uk": 0.12,
}
MAX_BYTES = 8_000_000

Fetcher = Callable[[str, dict, dict], bytes]


class FetchError(RuntimeError):
    pass


def redact(url: str) -> str:
    return re.sub(r"([?&](?:{})=)[^&]+".format("|".join(SECRET_PARAMS)), r"\1REDACTED", url, flags=re.I)


def _urlopen_fetch(url: str, headers: dict, _params: dict) -> bytes:
    request = Request(url, headers=headers)
    with urlopen(request, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise FetchError("response exceeds size limit")
    return data


class HttpClient:
    def __init__(
        self,
        cache_dir: Path | None = None,
        fetch: Fetcher | None = None,
        ttl_seconds: int = 14 * 24 * 3600,
        retries: int = 3,
    ):
        self.fetch = fetch or _urlopen_fetch
        self.retries = retries
        self.ttl = ttl_seconds
        self._lock = threading.Lock()
        self._next: dict[str, float] = {}
        self.stats = {"requests": 0, "cache_hits": 0, "errors": 0}
        self._db = None
        if cache_dir is not None:
            cache_dir.mkdir(parents=True, exist_ok=True)
            self._db = sqlite3.connect(cache_dir / "http_cache.sqlite", check_same_thread=False)
            self._db.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, at REAL, body BLOB)")

    # ------------------------------------------------------------- cache
    def _cache_get(self, key: str) -> bytes | None:
        if self._db is None:
            return None
        with self._lock:
            row = self._db.execute("SELECT at, body FROM cache WHERE key=?", (key,)).fetchone()
        if row and time.time() - row[0] < self.ttl:
            return row[1]
        return None

    def _cache_put(self, key: str, body: bytes) -> None:
        if self._db is None:
            return
        with self._lock:
            self._db.execute("REPLACE INTO cache VALUES (?, ?, ?)", (key, time.time(), body))
            self._db.commit()

    # ------------------------------------------------------------ pacing
    def _pace(self, host: str) -> None:
        interval = HOST_INTERVAL.get(host, 0.25)
        with self._lock:
            now = time.monotonic()
            slot = max(self._next.get(host, now), now)
            self._next[host] = slot + interval
        if slot > now:
            time.sleep(slot - now)

    # ------------------------------------------------------------- fetch
    def get(self, url: str, headers: dict | None = None, **params) -> bytes:
        clean = {k: v for k, v in params.items() if v is not None}
        full = url + ("?" + urlencode(clean, doseq=True) if clean else "")
        # Different representations (XML vs JSON) must not share cache entries.
        accept = next((v for k, v in (headers or {}).items() if k.lower() == "accept"), "application/json")
        key = redact(full) + "|accept=" + accept
        cached = self._cache_get(key)
        if cached is not None:
            self.stats["cache_hits"] += 1
            return cached
        host = urlsplit(url).netloc
        all_headers = {"User-Agent": USER_AGENT, "Accept": "application/json", **(headers or {})}
        delay = 1.0
        for attempt in range(self.retries + 1):
            self._pace(host)
            self.stats["requests"] += 1
            try:
                body = self.fetch(full, all_headers, clean)
                if len(body) > MAX_BYTES:
                    raise FetchError("response exceeds size limit")
                self._cache_put(key, body)
                return body
            except HTTPError as exc:
                retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
                if exc.code not in (429, 500, 502, 503, 504) or attempt == self.retries:
                    self.stats["errors"] += 1
                    raise FetchError(f"HTTP {exc.code} from {host}") from None
                if retry_after.isdigit() and int(retry_after) <= 30:
                    delay = float(retry_after)
            except (URLError, TimeoutError, ConnectionError, OSError) as exc:
                if attempt == self.retries:
                    self.stats["errors"] += 1
                    raise FetchError(f"{type(exc).__name__} from {host}") from None
            time.sleep(delay)
            delay *= 2
        raise FetchError("unreachable")

    def get_json(self, url: str, headers: dict | None = None, **params) -> dict:
        body = self.get(url, headers, **params)
        try:
            return json.loads(body)
        except json.JSONDecodeError as exc:
            raise FetchError(f"invalid JSON from {urlsplit(url).netloc}") from exc

    def get_text(self, url: str, headers: dict | None = None, **params) -> str:
        return self.get(url, {"Accept": "*/*", **(headers or {})}, **params).decode("utf-8", "replace")
