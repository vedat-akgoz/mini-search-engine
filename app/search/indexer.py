from __future__ import annotations

import sqlite3
from collections import Counter

from app.utils import normalize_url, term_frequencies, tokenize, utc_now_iso


class PageIndexer:
    """
    Persists crawled pages and builds a simple inverted index in SQLite.
    Also writes raw crawl data into data/storage/p.data
    """

    def index_page(
        self,
        conn: sqlite3.Connection,
        *,
        job_id: int,
        url: str,
        origin_url: str,
        depth: int,
        title: str,
        content_text: str,
        status_code: int,
    ) -> int:
        normalized_url = normalize_url(url)
        if not normalized_url:
            raise ValueError(f"Cannot index unsupported URL: {url}")

        fetched_at = utc_now_iso()

        conn.execute(
            """
            INSERT INTO pages (
                job_id,
                url,
                normalized_url,
                origin_url,
                depth,
                title,
                content_text,
                status_code,
                fetched_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id, normalized_url) DO UPDATE SET
                url = excluded.url,
                origin_url = excluded.origin_url,
                depth = excluded.depth,
                title = excluded.title,
                content_text = excluded.content_text,
                status_code = excluded.status_code,
                fetched_at = excluded.fetched_at
            """,
            (
                job_id,
                url,
                normalized_url,
                origin_url,
                depth,
                title,
                content_text,
                status_code,
                fetched_at,
            ),
        )

        page_row = conn.execute(
            """
            SELECT id
            FROM pages
            WHERE job_id = ? AND normalized_url = ?
            """,
            (job_id, normalized_url),
        ).fetchone()

        if page_row is None:
            raise RuntimeError("Failed to retrieve page row after indexing.")

        page_id = page_row["id"]

        conn.execute(
            """
            DELETE FROM page_terms
            WHERE page_id = ?
            """,
            (page_id,),
        )

        title_tokens = tokenize(title)
        body_freqs: Counter[str] = term_frequencies(content_text)
        title_token_set = set(title_tokens)

        # 🔥 p.data için dosya aç
        storage_path = "data/storage/p.data"
        
        with open(storage_path, "a", encoding="utf-8") as f:

            for term, frequency in body_freqs.items():
                conn.execute(
                    """
                    INSERT INTO page_terms (job_id, page_id, term, frequency, in_title)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        job_id,
                        page_id,
                        term,
                        frequency,
                        1 if term in title_token_set else 0,
                    ),
                )

                # 🔥 p.data yazımı
                f.write(f"{term} {url} {origin_url} {depth} {frequency}\n")

            # title-only terms
            for term in title_token_set:
                if term not in body_freqs:
                    conn.execute(
                        """
                        INSERT INTO page_terms (job_id, page_id, term, frequency, in_title)
                        VALUES (?, ?, ?, ?, 1)
                        """,
                        (job_id, page_id, term, 0),
                    )

                    # 🔥 p.data yazımı
                    f.write(f"{term} {url} {origin_url} {depth} 0\n")

        conn.commit()
        return page_id