from __future__ import annotations

from app.crawler.manager import CrawlerManager


class CrawlService:
    """
    Thin service layer over CrawlerManager.
    Keeps web routes decoupled from crawler internals.
    """

    def __init__(self, manager: CrawlerManager) -> None:
        self.manager = manager

    def start_indexing(self, origin: str, max_depth: int) -> int:
        return self.manager.start_job(origin, max_depth)

    def list_jobs(self) -> list[dict]:
        return self.manager.list_jobs()

    def get_job(self, job_id: int) -> dict | None:
        return self.manager.get_job(job_id)

    def get_global_status(self) -> dict:
        return self.manager.get_global_status()