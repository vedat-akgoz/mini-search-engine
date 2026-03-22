from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.utils import normalize_url


@dataclass(slots=True)
class FetchResult:
    final_url: str
    status_code: int
    content_type: str
    content_bytes: bytes


class FetchError(Exception):
    """Base class for fetch-related errors."""


class UnsupportedContentTypeError(FetchError):
    """Raised when the response is not HTML."""


class ResponseTooLargeError(FetchError):
    """Raised when the response body exceeds the configured size limit."""


class Fetcher:
    """
    Small urllib-based fetcher for HTML pages.

    Behavior:
    - follows redirects handled by urllib
    - accepts only text/html content
    - enforces timeout
    - enforces maximum response size
    """

    def __init__(
        self,
        timeout: int,
        max_content_bytes: int,
        user_agent: str,
    ) -> None:
        self.timeout = timeout
        self.max_content_bytes = max_content_bytes
        self.user_agent = user_agent

    def fetch(self, url: str) -> FetchResult:
        normalized = normalize_url(url)
        if not normalized:
            raise FetchError(f"Invalid or unsupported URL: {url}")

        request = Request(
            normalized,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml",
            },
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                status_code = getattr(response, "status", 200)
                content_type = response.headers.get("Content-Type", "")

                if "text/html" not in content_type.lower():
                    raise UnsupportedContentTypeError(
                        f"Unsupported content type for {normalized}: {content_type}"
                    )

                content_bytes = response.read(self.max_content_bytes + 1)
                if len(content_bytes) > self.max_content_bytes:
                    raise ResponseTooLargeError(
                        f"Response too large for {normalized}: "
                        f"{len(content_bytes)} bytes > {self.max_content_bytes}"
                    )

                final_url = response.geturl()
                final_normalized = normalize_url(final_url) or normalized

                return FetchResult(
                    final_url=final_normalized,
                    status_code=status_code,
                    content_type=content_type,
                    content_bytes=content_bytes,
                )

        except HTTPError as exc:
            raise FetchError(f"HTTP error for {normalized}: {exc.code}") from exc
        except URLError as exc:
            raise FetchError(f"URL error for {normalized}: {exc.reason}") from exc
        except TimeoutError as exc:
            raise FetchError(f"Timeout while fetching {normalized}") from exc

    @staticmethod
    def decode_content(content_bytes: bytes, content_type: str) -> str:
        """
        Decode response bytes into text.

        Tries charset from Content-Type, then UTF-8 fallback, then Latin-1.
        """
        charset = "utf-8"

        lower_ct = content_type.lower()
        if "charset=" in lower_ct:
            charset = lower_ct.split("charset=", 1)[1].split(";", 1)[0].strip()

        try:
            return content_bytes.decode(charset, errors="replace")
        except LookupError:
            return content_bytes.decode("utf-8", errors="replace")