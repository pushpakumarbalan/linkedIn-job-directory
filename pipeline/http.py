"""Small HTTP client on the standard library: JSON in, JSON out, polite retries."""

from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request

from .config import settings, user_agent


class FetchError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def fetch_json(url: str, *, method: str = "GET", body: dict | None = None,
               timeout: float | None = None, retries: int | None = None,
               headers: dict | None = None):
    """Fetch a URL and decode JSON. Retries on 429/5xx and network errors.

    A 404 raises FetchError(status=404) immediately: for job boards it means the
    board does not exist, which discovery relies on.
    """
    cfg = settings()["fetch"]
    timeout = timeout or cfg["timeout_seconds"]
    retries = cfg["retries"] if retries is None else retries
    data = json.dumps(body).encode() if body is not None else None
    hdrs = {"User-Agent": user_agent(), "Accept": "application/json"}
    if data is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})

    last: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            return json.loads(raw.decode("utf-8")) if raw else None
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raise FetchError(f"HTTP {e.code} for {url}", e.code) from None
            last = FetchError(f"HTTP {e.code} for {url}", e.code)
            if e.code not in (429, 500, 502, 503, 504):
                raise last from None
            wait = _retry_after(e) or (2 ** attempt + random.random())
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
            last = FetchError(f"{type(e).__name__}: {e} for {url}")
            wait = 2 ** attempt + random.random()
        if attempt < retries:
            time.sleep(min(wait, 30))
    raise last  # type: ignore[misc]


def _retry_after(e: urllib.error.HTTPError) -> float | None:
    value = e.headers.get("Retry-After") if e.headers else None
    try:
        return float(value) if value else None
    except ValueError:
        return None
