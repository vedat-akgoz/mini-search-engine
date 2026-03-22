from __future__ import annotations

import sqlite3
import threading
from queue import Empty
from typing import TYPE_CHECKING

from app.crawler.dedup import DedupStore
from app.crawler.fetcher import FetchError, Fetcher
from app.crawler.frontier import CrawlTask, Frontier
from app.crawler.parser import parse_html
from app.crawler.rate_limiter import RateLimiter
from app.crawler.status import StatusTracker
from app.search.indexer import PageIndexer
from app.utils import normalize_url, utc_now_iso

if TYPE_CHECKING:
    from app.crawler.manager import CrawlerManager


class CrawlWorker(threading.Thread):
    """
    Worker thread that consumes crawl tasks from the shared frontier.

    Responsibilities:
    - dequeue tasks
    - rate limit requests
    - fetch page
    - parse title/text/links
    - index page into SQLite
    - enqueue discovered child links
    - update job counters/state
    """

    def __init__(
        self,
        *,
        manager: "CrawlerManager",
        worker_id: int,
        frontier: Frontier,
        fetcher: Fetcher,
        dedup_store: DedupStore,
        indexer: PageIndexer,
        rate_limiter: RateLimiter,
        status_tracker: StatusTracker,
    ) -> None:
        super().__init__(name=f"crawl-worker-{worker_id}", daemon=True)
        self.manager = manager
        self.worker_id = worker_id
        self.frontier = frontier
        self.fetcher = fetcher
        self.dedup_store = dedup_store
        self.indexer = indexer
        self.rate_limiter = rate_limiter
        self.status_tracker = status_tracker
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        while not self._stop_event.is_set():
            task = self.frontier.get(block=True, timeout=0.5)
            if task is None:
                continue

            try:
                self._process_task(task)
            finally:
                self.frontier.task_done()

    def _process_task(self, task: CrawlTask) -> None:
        conn = self.manager.create_connection()
        normalized_url = normalize_url(task.url)
        if not normalized_url:
            self.manager.increment_failed(conn, task.job_id, reason="invalid_normalized_url")
            conn.close()
            return

        self.status_tracker.increment_active_workers(task.job_id)
        self.dedup_store.mark_processing(conn, task.job_id, normalized_url)
        self.manager.touch_job(conn, task.job_id)

        try:
            waited = self.rate_limiter.acquire()
            self.status_tracker.set_throttled(task.job_id, waited > 0)

            fetch_result = self.fetcher.fetch(task.url)
            html_text = self.fetcher.decode_content(
                fetch_result.content_bytes,
                fetch_result.content_type,
            )

            parsed = parse_html(html_text, base_url=fetch_result.final_url)

            self.indexer.index_page(
                conn,
                job_id=task.job_id,
                url=fetch_result.final_url,
                origin_url=task.origin_url,
                depth=task.depth,
                title=parsed.title,
                content_text=parsed.text,
                status_code=fetch_result.status_code,
            )

            self.dedup_store.mark_done(conn, task.job_id, normalized_url)
            self.manager.increment_processed(conn, task.job_id)

            self._enqueue_children(
                conn=conn,
                parent_task=task,
                child_links=parsed.links,
            )

        except FetchError:
            self.dedup_store.mark_failed(conn, task.job_id, normalized_url)
            self.manager.increment_failed(conn, task.job_id, reason="fetch_error")
        except Exception:
            self.dedup_store.mark_failed(conn, task.job_id, normalized_url)
            self.manager.increment_failed(conn, task.job_id, reason="unexpected_worker_error")
        finally:
            self.status_tracker.decrement_active_workers(task.job_id)
            self.status_tracker.set_throttled(task.job_id, False)
            self.manager.sync_runtime_state_to_db(conn, task.job_id)
            self.manager.try_mark_job_completed(conn, task.job_id)
            conn.close()

    def _enqueue_children(
        self,
        *,
        conn: sqlite3.Connection,
        parent_task: CrawlTask,
        child_links: list[str],
    ) -> None:
        next_depth = parent_task.depth + 1
        max_depth = self.manager.get_job_max_depth(conn, parent_task.job_id)

        if next_depth > max_depth:
            return

        for link in child_links:
            normalized = self.dedup_store.try_enqueue(
                conn,
                parent_task.job_id,
                link,
                next_depth,
            )
            if not normalized:
                continue

            child_task = CrawlTask(
                job_id=parent_task.job_id,
                origin_url=parent_task.origin_url,
                url=normalized,
                depth=next_depth,
            )

            enqueued = self.frontier.put(child_task, block=False)
            if enqueued:
                self.manager.increment_discovered(conn, parent_task.job_id)
                self.manager.update_queue_depth(conn, parent_task.job_id, self.frontier.qsize())
            else:
                # Queue full: revert this URL back to failed-to-queue state so it won't look pending forever
                self.status_tracker.set_throttled(parent_task.job_id, True)
                self.dedup_store.mark_failed(conn, parent_task.job_id, normalized)
                self.manager.update_queue_depth(conn, parent_task.job_id, self.frontier.qsize())