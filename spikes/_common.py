"""Shared helpers for the feasibility spike scripts.

Standard library only. Responses are cached under spikes/.cache/ (git-ignored)
so re-running a script does not spend API quota. API keys are read from
environment variables and are never printed or written to disk.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

CACHE_DIR = Path(__file__).parent / ".cache"
JST = ZoneInfo("Asia/Tokyo")
USER_AGENT = "sports-radar-feasibility-spike/0.1 (personal, non-commercial)"

_last_call: dict[str, float] = {}
calls_made: dict[str, int] = {}


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Environment variable {name} is not set. See spikes/README.md.")
    return value


def redact(url: str) -> str:
    return re.sub(r"(apikey=)[^&]+", r"\1***", url)


def get_json(
    provider: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    min_interval: float = 0.0,
    use_cache: bool = True,
) -> tuple[int, dict | list | None, dict[str, str]]:
    """GET a JSON URL with per-provider throttling and an on-disk cache.

    Returns (status, parsed_json_or_None, response_headers).
    The cache key excludes secrets (headers are not part of it).
    """
    CACHE_DIR.mkdir(exist_ok=True)
    key = hashlib.sha256(redact(url).encode()).hexdigest()[:24]
    cache_file = CACHE_DIR / f"{provider}-{key}.json"
    if use_cache and cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        return cached["status"], cached["body"], cached["headers"]

    wait = min_interval - (time.monotonic() - _last_call.get(provider, 0.0))
    if wait > 0:
        time.sleep(wait)

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status, raw, resp_headers = resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as err:
        status, raw, resp_headers = err.code, err.read(), dict(err.headers)
    _last_call[provider] = time.monotonic()
    calls_made[provider] = calls_made.get(provider, 0) + 1

    try:
        body = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        body = {"_non_json": raw[:300].decode("utf-8", "replace")}

    if status == 200 and use_cache:
        cache_file.write_text(
            json.dumps({"url": redact(url), "status": status, "body": body, "headers": resp_headers}),
            encoding="utf-8",
        )
    return status, body, resp_headers


def parse_utc(value: str) -> datetime:
    """Parse an ISO-8601 timestamp; naive values are treated as UTC."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def to_jst(value: str) -> str:
    return parse_utc(value).astimezone(JST).strftime("%Y-%m-%d %H:%M JST")


def section(title: str) -> None:
    print(f"\n=== {title} ===")
