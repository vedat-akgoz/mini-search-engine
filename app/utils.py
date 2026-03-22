from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Iterable
from urllib.parse import urljoin, urlparse, urlunparse


TOKEN_RE = re.compile(r"[a-zA-Z0-9]{2,}")
WHITESPACE_RE = re.compile(r"\s+")


def utc_now_iso() -> str:
    """Return the current UTC time in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace and trim the string."""
    return WHITESPACE_RE.sub(" ", text).strip()


def tokenize(text: str) -> list[str]:
    """
    Convert text into normalized searchable tokens.
    Keeps simple alphanumeric tokens of length >= 2.
    """
    if not text:
        return []
    return [match.group(0).lower() for match in TOKEN_RE.finditer(text)]


def term_frequencies(text: str) -> Counter[str]:
    """Return token frequency counts for a text."""
    return Counter(tokenize(text))


def normalize_url(url: str, base_url: str | None = None) -> str | None:
    """
    Normalize a URL for deduplication.

    Rules:
    - resolve relative URLs against base_url if provided
    - keep only http/https
    - lowercase scheme and hostname
    - remove fragment
    - normalize empty path to '/'
    - remove default ports (80 for http, 443 for https)
    - strip surrounding whitespace
    """
    if not url:
        return None

    url = url.strip()
    if not url:
        return None

    if base_url:
        url = urljoin(base_url, url)

    parsed = urlparse(url)

    if parsed.scheme.lower() not in {"http", "https"}:
        return None

    hostname = parsed.hostname.lower() if parsed.hostname else ""
    if not hostname:
        return None

    scheme = parsed.scheme.lower()

    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        netloc = hostname
    elif port:
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname

    path = parsed.path or "/"

    normalized = parsed._replace(
        scheme=scheme,
        netloc=netloc,
        path=path,
        params="",
        fragment="",
    )
    return urlunparse(normalized)


def is_supported_url(url: str) -> bool:
    """Return True if the URL uses http or https."""
    parsed = urlparse(url)
    return parsed.scheme.lower() in {"http", "https"}


def unique_preserve_order(items: Iterable[str]) -> list[str]:
    """Deduplicate while preserving original order."""
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result