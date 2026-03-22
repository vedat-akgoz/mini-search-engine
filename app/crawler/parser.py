from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from typing import List

from app.utils import normalize_url, normalize_whitespace, unique_preserve_order


@dataclass(slots=True)
class ParsedDocument:
    title: str
    text: str
    links: list[str]


class _HTMLContentParser(HTMLParser):
    """
    Lightweight HTML parser that extracts:
    - title text
    - visible text
    - anchor links

    It ignores content inside script/style/noscript tags.
    """

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url

        self._in_title = False
        self._ignored_tag_stack: list[str] = []

        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()

        if tag in {"script", "style", "noscript"}:
            self._ignored_tag_stack.append(tag)
            return

        if tag == "title":
            self._in_title = True
            return

        if tag == "a":
            href = None
            for key, value in attrs:
                if key and key.lower() == "href":
                    href = value
                    break

            if href:
                normalized = normalize_url(href, base_url=self.base_url)
                if normalized:
                    self.links.append(normalized)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()

        if tag == "title":
            self._in_title = False
            return

        if self._ignored_tag_stack and self._ignored_tag_stack[-1] == tag:
            self._ignored_tag_stack.pop()

    def handle_data(self, data: str) -> None:
        if not data or self._ignored_tag_stack:
            return

        cleaned = normalize_whitespace(data)
        if not cleaned:
            return

        if self._in_title:
            self.title_parts.append(cleaned)
        else:
            self.text_parts.append(cleaned)


def parse_html(html: str, base_url: str) -> ParsedDocument:
    """
    Parse HTML into a title, visible text, and normalized outgoing links.
    """
    parser = _HTMLContentParser(base_url=base_url)
    parser.feed(html)
    parser.close()

    title = normalize_whitespace(" ".join(parser.title_parts))
    text = normalize_whitespace(" ".join(parser.text_parts))
    links = unique_preserve_order(parser.links)

    return ParsedDocument(title=title, text=text, links=links)