from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from app.search.scorer import compute_score
from app.utils import tokenize


@dataclass(slots=True)
class SearchResult:
    relevant_url: str
    origin_url: str
    depth: int
    score: int
    title: str


class SearchQueryEngine:
    """
    Executes search queries against the SQLite-backed inverted index.
    """

    def __init__(self, result_limit: int = 50) -> None:
        self.result_limit = result_limit

    def search(self, conn: sqlite3.Connection, query: str) -> list[SearchResult]:
        query_terms = tokenize(query)
        if not query_terms:
            return []

        unique_terms = list(dict.fromkeys(query_terms))
        placeholders = ",".join("?" for _ in unique_terms)

        rows = conn.execute(
            f"""
            SELECT
                p.id AS page_id,
                p.url AS relevant_url,
                p.origin_url AS origin_url,
                p.depth AS depth,
                p.title AS title,
                pt.term AS term,
                pt.frequency AS frequency,
                pt.in_title AS in_title
            FROM page_terms pt
            JOIN pages p ON p.id = pt.page_id
            WHERE pt.term IN ({placeholders})
            """,
            unique_terms,
        ).fetchall()

        if not rows:
            return []

        aggregated: dict[int, dict[str, object]] = {}

        for row in rows:
            page_id = row["page_id"]
            page_entry = aggregated.setdefault(
                page_id,
                {
                    "relevant_url": row["relevant_url"],
                    "origin_url": row["origin_url"],
                    "depth": row["depth"],
                    "title": row["title"],
                    "matched_terms": set(),
                    "title_matches": 0,
                    "body_frequency_sum": 0,
                },
            )

            matched_terms = page_entry["matched_terms"]
            assert isinstance(matched_terms, set)
            matched_terms.add(row["term"])

            if row["in_title"]:
                page_entry["title_matches"] = int(page_entry["title_matches"]) + 1

            page_entry["body_frequency_sum"] = int(page_entry["body_frequency_sum"]) + int(row["frequency"])

        results: list[SearchResult] = []

        for page_entry in aggregated.values():
            matched_terms = page_entry["matched_terms"]
            assert isinstance(matched_terms, set)

            score_breakdown = compute_score(
                matched_query_terms=len(matched_terms),
                total_query_terms=len(unique_terms),
                title_matches=int(page_entry["title_matches"]),
                body_frequency_sum=int(page_entry["body_frequency_sum"]),
                depth=int(page_entry["depth"]),
            )

            results.append(
                SearchResult(
                    relevant_url=str(page_entry["relevant_url"]),
                    origin_url=str(page_entry["origin_url"]),
                    depth=int(page_entry["depth"]),
                    score=score_breakdown.score,
                    title=str(page_entry["title"]),
                )
            )

        results.sort(key=lambda r: (-r.score, r.depth, r.relevant_url))
        return results[: self.result_limit]