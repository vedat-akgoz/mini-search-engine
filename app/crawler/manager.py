from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

from app.crawler.dedup import DedupStore
from app.crawler.fetcher import Fetcher
from app.crawler.frontier import CrawlTask, Frontier
from app.crawler.rate_limiter import RateLimiter
from app.crawler.status import StatusTracker
from app.crawler.worker import CrawlWorker
from app.search.indexer import PageIndexer
from app.utils import normalize_url, utc_now_iso


class CrawlerManager:
    """
    Central coordinator for crawl jobs and worker threads.
    """

    def __init__(
        self,
        *,
        db_path: str | Path,
        max_workers: int,
        max_queue_size: int,
        rate_limit_per_sec: float,
        request_timeout: int,
        max_content_bytes: int,
        user_agent: str,
    ) -> None:
        self.db_path = str(db_path)
        self.frontier = Frontier(maxsize=max_queue_size)
        self.status_tracker = StatusTracker()
        self.dedup_store = DedupStore()
        self.indexer = PageIndexer()
        self.rate_limiter = RateLimiter(rate_limit_per_sec)
        self.fetcher = Fetcher(
            timeout=request_timeout,
            max_content_bytes=max_content_bytes,
            user_agent=user_agent,
        )

        self.max_workers = max_workers
        self._workers: list[CrawlWorker] = []
        self._workers_started = False
        self._manager_lock = threading.Lock()
        self._db_write_lock = threading.Lock()

    def create_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            self.db_path,
            check_same_thread=False,
            timeout=30.0,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def execute_write(
        self,
        conn: sqlite3.Connection,
        query: str,
        params: tuple[Any, ...] = (),
    ) -> sqlite3.Cursor:
        with self._db_write_lock:
            cursor = conn.execute(query, params)
            conn.commit()
            return cursor

    def execute_read(
        self,
        conn: sqlite3.Connection,
        query: str,
        params: tuple[Any, ...] = (),
    ) -> sqlite3.Cursor:
        return conn.execute(query, params)

    def start_workers(self) -> None:
        with self._manager_lock:
            if self._workers_started:
                return

            for worker_id in range(1, self.max_workers + 1):
                worker = CrawlWorker(
                    manager=self,
                    worker_id=worker_id,
                    frontier=self.frontier,
                    fetcher=self.fetcher,
                    dedup_store=self.dedup_store,
                    indexer=self.indexer,
                    rate_limiter=self.rate_limiter,
                    status_tracker=self.status_tracker,
                )
                worker.start()
                self._workers.append(worker)

            self._workers_started = True

    def shutdown_workers(self) -> None:
        with self._manager_lock:
            for worker in self._workers:
                worker.stop()

            for worker in self._workers:
                worker.join(timeout=1.0)

            self._workers.clear()
            self._workers_started = False

    def start_job(self, origin_url: str, max_depth: int) -> int:
        normalized_origin = normalize_url(origin_url)
        if not normalized_origin:
            raise ValueError("Invalid or unsupported origin URL.")

        if max_depth < 0:
            raise ValueError("max_depth must be >= 0")

        self.start_workers()

        conn = self.create_connection()
        now = utc_now_iso()

        try:
            cursor = self.execute_write(
                conn,
                """
                INSERT INTO crawl_jobs (
                    origin_url,
                    max_depth,
                    status,
                    created_at,
                    updated_at,
                    processed_count,
                    discovered_count,
                    failed_count,
                    queue_depth,
                    throttled
                )
                VALUES (?, ?, 'running', ?, ?, 0, 1, 0, 1, 0)
                """,
                (normalized_origin, max_depth, now, now),
            )
            job_id = cursor.lastrowid
            if job_id is None:
                raise RuntimeError("Failed to create crawl job.")

            inserted = self.dedup_store.try_enqueue(conn, job_id, normalized_origin, 0)
            if not inserted:
                raise RuntimeError("Failed to register origin URL in seen_urls.")

            enqueued = self.frontier.put(
                CrawlTask(
                    job_id=job_id,
                    origin_url=normalized_origin,
                    url=normalized_origin,
                    depth=0,
                ),
                block=False,
            )
            if not enqueued:
                self.execute_write(
                    conn,
                    """
                    UPDATE crawl_jobs
                    SET status = 'failed', updated_at = ?, throttled = 1
                    WHERE id = ?
                    """,
                    (utc_now_iso(), job_id),
                )
                raise RuntimeError("Frontier queue is full; could not start crawl job.")

            self.status_tracker.ensure_job(job_id)
            self.update_queue_depth(conn, job_id, self.frontier.qsize())
            return job_id
        finally:
            conn.close()

    def get_job(self, job_id: int) -> dict | None:
        conn = self.create_connection()
        try:
            row = self.execute_read(
                conn,
                """
                SELECT id, origin_url, max_depth, status, created_at, updated_at,
                       processed_count, discovered_count, failed_count, queue_depth, throttled
                FROM crawl_jobs
                WHERE id = ?
                """,
                (job_id,),
            ).fetchone()

            if row is None:
                return None

            result = dict(row)
            result.update(self.status_tracker.get_job_snapshot(job_id))
            return result
        finally:
            conn.close()

    def list_jobs(self) -> list[dict]:
        conn = self.create_connection()
        try:
            rows = self.execute_read(
                conn,
                """
                SELECT id, origin_url, max_depth, status, created_at, updated_at,
                       processed_count, discovered_count, failed_count, queue_depth, throttled
                FROM crawl_jobs
                ORDER BY id DESC
                """
            ).fetchall()

            jobs = []
            for row in rows:
                job = dict(row)
                job.update(self.status_tracker.get_job_snapshot(job["id"]))
                jobs.append(job)
            return jobs
        finally:
            conn.close()

    def get_global_status(self) -> dict:
        jobs = self.list_jobs()
        runtime = self.status_tracker.get_global_snapshot()

        return {
            "jobs": jobs,
            "global": {
                "active_jobs": sum(1 for job in jobs if job["status"] in {"pending", "running"}),
                "active_workers": runtime["active_workers"],
                "queue_depth": self.frontier.qsize(),
                "throttled": runtime["throttled"],
            },
        }

    def get_job_max_depth(self, conn: sqlite3.Connection, job_id: int) -> int:
        row = self.execute_read(
            conn,
            "SELECT max_depth FROM crawl_jobs WHERE id = ?",
            (job_id,),
        ).fetchone()

        if row is None:
            raise ValueError(f"Job not found: {job_id}")

        return int(row["max_depth"])

    def touch_job(self, conn: sqlite3.Connection, job_id: int) -> None:
        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET updated_at = ?
            WHERE id = ?
            """,
            (utc_now_iso(), job_id),
        )

    def increment_processed(self, conn: sqlite3.Connection, job_id: int) -> None:
        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET processed_count = processed_count + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (utc_now_iso(), job_id),
        )

    def increment_discovered(self, conn: sqlite3.Connection, job_id: int) -> None:
        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET discovered_count = discovered_count + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (utc_now_iso(), job_id),
        )

    def increment_failed(self, conn: sqlite3.Connection, job_id: int, reason: str | None = None) -> None:
        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET failed_count = failed_count + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (utc_now_iso(), job_id),
        )

    def update_queue_depth(self, conn: sqlite3.Connection, job_id: int, queue_depth: int) -> None:
        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET queue_depth = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (queue_depth, utc_now_iso(), job_id),
        )

    def sync_runtime_state_to_db(self, conn: sqlite3.Connection, job_id: int) -> None:
        snapshot = self.status_tracker.get_job_snapshot(job_id)

        self.execute_write(
            conn,
            """
            UPDATE crawl_jobs
            SET queue_depth = ?,
                throttled = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                self.frontier.qsize(),
                1 if snapshot["throttled"] else 0,
                utc_now_iso(),
                job_id,
            ),
        )

    def try_mark_job_completed(self, conn: sqlite3.Connection, job_id: int) -> None:
        snapshot = self.status_tracker.get_job_snapshot(job_id)

        row = self.execute_read(
            conn,
            """
            SELECT status
            FROM crawl_jobs
            WHERE id = ?
            """,
            (job_id,),
        ).fetchone()

        if row is None or row["status"] != "running":
            return

        if self.frontier.qsize() == 0 and int(snapshot["active_workers"]) == 0:
            self.execute_write(
                conn,
                """
                UPDATE crawl_jobs
                SET status = 'completed',
                    queue_depth = 0,
                    updated_at = ?
                WHERE id = ?
                """,
                (utc_now_iso(), job_id),
            )
            self.status_tracker.remove_job(job_id)