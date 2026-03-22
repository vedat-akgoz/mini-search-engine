from __future__ import annotations

import threading
from dataclasses import dataclass


@dataclass(slots=True)
class JobRuntimeStatus:
    """
    In-memory runtime state for a crawl job.
    This complements persisted DB status fields.
    """
    active_workers: int = 0
    throttled: bool = False


class StatusTracker:
    """
    Central in-memory tracker for runtime crawler state.

    DB keeps durable counters like processed_count, queue_depth, etc.
    This class keeps fast runtime-only values such as active_workers
    and a best-effort throttled flag per job.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[int, JobRuntimeStatus] = {}

    def ensure_job(self, job_id: int) -> None:
        with self._lock:
            self._jobs.setdefault(job_id, JobRuntimeStatus())

    def remove_job(self, job_id: int) -> None:
        with self._lock:
            self._jobs.pop(job_id, None)

    def increment_active_workers(self, job_id: int) -> None:
        with self._lock:
            state = self._jobs.setdefault(job_id, JobRuntimeStatus())
            state.active_workers += 1

    def decrement_active_workers(self, job_id: int) -> None:
        with self._lock:
            state = self._jobs.setdefault(job_id, JobRuntimeStatus())
            if state.active_workers > 0:
                state.active_workers -= 1

    def set_throttled(self, job_id: int, throttled: bool) -> None:
        with self._lock:
            state = self._jobs.setdefault(job_id, JobRuntimeStatus())
            state.throttled = throttled

    def get_job_snapshot(self, job_id: int) -> dict[str, int | bool]:
        with self._lock:
            state = self._jobs.get(job_id, JobRuntimeStatus())
            return {
                "active_workers": state.active_workers,
                "throttled": state.throttled,
            }

    def get_global_snapshot(self) -> dict[str, int | bool]:
        with self._lock:
            active_workers = sum(job.active_workers for job in self._jobs.values())
            throttled = any(job.throttled for job in self._jobs.values())
            return {
                "active_workers": active_workers,
                "throttled": throttled,
            }