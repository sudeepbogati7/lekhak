"""Turns provider failures into ProviderError with a kind and, when known, a reset time."""
import json, re, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


class ProviderError(Exception):
    def __init__(self, kind: str, message: str, reset_at: float | None = None):
        super().__init__(message)
        self.kind = kind          # limit | auth | network | other
        self.message = message
        self.reset_at = reset_at


def next_pacific_midnight(now: float | None = None) -> float:
    tz = ZoneInfo("America/Los_Angeles")
    cur = datetime.fromtimestamp(now or time.time(), tz)
    nxt = (cur + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return nxt.timestamp()


def _message(body: str) -> str:
    try:
        d = json.loads(body)
        err = d.get("error", d)
        if isinstance(err, dict):
            return str(err.get("message") or err)[:300]
        return str(err)[:300]
    except (ValueError, AttributeError):
        return (body or "").strip()[:300]


def _header(headers, name):
    if headers is None:
        return None
    try:
        return headers.get(name) or headers.get(name.title())
    except AttributeError:
        return None


def parse_http(provider: str, status: int, headers, body: str) -> ProviderError:
    msg = _message(body) or f"HTTP {status}"
    if status in (401, 403):
        return ProviderError("auth", msg)
    if status == 429:
        reset = None
        ra = _header(headers, "retry-after")
        if ra:
            try:
                reset = time.time() + float(ra)
            except ValueError:
                pass
        if reset is None and provider == "gemini" and re.search(r"per ?day|daily|PerDay", msg, re.I):
            reset = next_pacific_midnight()
        if reset is None:
            m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", msg)
            if m:
                reset = time.time() + int(m.group(1) or 0) * 60 + float(m.group(2))
        return ProviderError("limit", msg, reset or time.time() + 60)
    return ProviderError("other", msg)


def parse_cli(provider: str, text: str) -> ProviderError:
    low = text.lower()
    if "limit" in low and ("usage limit" in low or "hit your" in low or "rate limit" in low or "reached" in low):
        reset = None
        m = re.search(r"\|(\d{9,})", text)
        if m:
            reset = float(m.group(1))
        return ProviderError("limit", text.split("|")[0].strip()[:300], reset or time.time() + 15 * 60)
    if "not logged in" in low or "login" in low and "auth" in low or "invalid api key" in low or "/login" in low:
        return ProviderError("auth", text.strip()[:300])
    return ProviderError("other", text.strip()[:300] or f"{provider} failed")
