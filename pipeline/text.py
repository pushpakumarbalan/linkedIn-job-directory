"""Text helpers: HTML to plain text, dates, and salary ranges."""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


def html_to_text(value: str | None) -> str:
    if not value:
        return ""
    # Greenhouse returns HTML-escaped HTML, so unescape before and after stripping.
    text = html.unescape(value)
    text = re.sub(r"(?i)<\s*(br|/p|/div|/li|/h\d)\s*/?>", "\n", text)
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    return _WS.sub(" ", text).strip()


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if dt else None


def parse_time(value) -> datetime | None:
    """Parse ISO strings, epoch seconds or epoch milliseconds."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        secs = value / 1000 if value > 10_000_000_000 else value
        return datetime.fromtimestamp(secs, tz=timezone.utc)
    s = str(value).strip()
    if s.isdigit():
        return parse_time(int(s))
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        try:
            dt = datetime.strptime(s[:10], "%Y-%m-%d")
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


_RELATIVE = re.compile(r"(?i)posted\s+(today|yesterday|(\d+)\+?\s+days?\s+ago)")


def parse_relative_posted(value: str | None, now: datetime | None = None) -> datetime | None:
    """Workday-style "Posted Today" / "Posted 3 Days Ago" / "Posted 30+ Days Ago"."""
    if not value:
        return None
    m = _RELATIVE.search(value)
    if not m:
        return None
    now = now or now_utc()
    word = m.group(1).lower()
    if word == "today":
        days = 0
    elif word == "yesterday":
        days = 1
    else:
        days = int(m.group(2))
    return (now - timedelta(days=days)).replace(hour=0, minute=0, second=0)


# Salary ranges such as "$150,000 - $220,000", "$150K–$220K USD", "€110K - €185K".
_MONEY = r"[$€£]\s?\d{2,3}(?:[,.]\d{3})*(?:\.\d+)?\s?[kK]?"
_RANGE = re.compile(rf"({_MONEY})\s*(?:-|–|—|to)\s*({_MONEY})(\s*(?:USD|CAD|EUR|GBP|AUD|SGD))?")


def extract_salary(text: str | None) -> str | None:
    if not text:
        return None
    m = _RANGE.search(text)
    if not m:
        return None
    lo, hi = _money_value(m.group(1)), _money_value(m.group(2))
    if lo is None or hi is None or hi < lo or lo < 10_000:
        return None  # hourly rates and stray numbers are skipped
    cur = (m.group(3) or "").strip()
    out = f"{_compact(m.group(1))} – {_compact(m.group(2))}"
    return f"{out} {cur}".strip()


def _money_value(s: str) -> float | None:
    k = s.strip().lower().endswith("k")
    digits = re.sub(r"[^\d.]", "", s.replace(",", ""))
    try:
        v = float(digits)
    except ValueError:
        return None
    return v * 1000 if k else v


def _compact(s: str) -> str:
    sym = s.strip()[0]
    v = _money_value(s)
    if v is None:
        return s.strip()
    return f"{sym}{round(v / 1000):,}K"
