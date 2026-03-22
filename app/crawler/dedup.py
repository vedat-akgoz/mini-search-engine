from __future__ import annotations

import sqlite3
import threading

from app.utils import normalize_url, utc_now_iso


class DedupStore:
    """
    Thread-safe deduplication helper backed by the seen_urls table.

    Main responsibilities:
    - normalize URLs
    - atomically mark URLs as seen for a given job
    - update per-URL crawl state
    """

    VALID_STATES = {"queued", "processing", "done", "failed"}

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def try_enqueue(self, conn: sqlite3.Connection, job_id: int, url: str, depth: int) -> str | None:
        """
        Try to register a normalized URL as newly discovered for a job.

        Returns the normalized URL if inserted successfully.
        Returns None if:
        - URL is invalid/unsupported
        - URL already exists for this job
        """
        normalized = normalize_url(url)
        if not normalized:
            return None

        with self._lock:
            try:
                conn.execute(
                    """
                    INSERT INTO seen_urls (job_id, normalized_url, depth, state, discovered_at)
                    VALUES (?, ?, ?, 'queued', ?)
                    """,
                    (job_id, normalized, depth, utc_now_iso()),
                )
                conn.commit()
                return normalized
            except sqlite3.IntegrityError:
                return None

    def mark_processing(self, conn: sqlite3.Connection, job_id: int, normalized_url: str) -> None:
        self._set_state(conn, job_id, normalized_url, "processing")

    def mark_done(self, conn: sqlite3.Connection, job_id: int, normalized_url: str) -> None:
        self._set_state(conn, job_id, normalized_url, "done")

    def mark_failed(self, conn: sqlite3.Connection, job_id: int, normalized_url: str) -> None:
        self._set_state(conn, job_id, normalized_url, "failed")

    def get_state(self, conn: sqlite3.Connection, job_id: int, normalized_url: str) -> str | None:
        row = conn.execute(
            """
            SELECT state
            FROM seen_urls
            WHERE job_id = ? AND normalized_url = ?
            """,
            (job_id, normalized_url),
        ).fetchone()
        return row["state"] if row else None

    def has_seen(self, conn: sqlite3.Connection, job_id: int, url: str) -> bool:
        normalized = normalize_url(url)
        if not normalized:
            return False

        row = conn.execute(
            """
            SELECT 1
            FROM seen_urls
            WHERE job_id = ? AND normalized_url = ?
            LIMIT 1
            """,
            (job_id, normalized),
        ).fetchone()
        return row is not None

    def _set_state(self, conn: sqlite3.Connection, job_id: int, normalized_url: str, state: str) -> None:
        if state not in self.VALID_STATES:
            raise ValueError(f"Invalid seen_urls state: {state}")

        with self._lock:
            conn.execute(
                """
                UPDATE seen_urls
                SET state = ?
                WHERE job_id = ? AND normalized_url = ?
                """,
                (state, job_id, normalized_url),
            )
            conn.commit()