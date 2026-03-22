from __future__ import annotations

from dataclasses import dataclass
from queue import Empty, Full, Queue
from typing import Optional


@dataclass(frozen=True, slots=True)
class CrawlTask:
    job_id: int
    origin_url: str
    url: str
    depth: int


class Frontier:
    """
    Thread-safe bounded queue for pending crawl tasks.
    Wraps queue.Queue so later code can stay decoupled from the queue implementation.
    """

    def __init__(self, maxsize: int) -> None:
        self._queue: Queue[CrawlTask] = Queue(maxsize=maxsize)

    def put(
        self,
        task: CrawlTask,
        block: bool = True,
        timeout: Optional[float] = None,
    ) -> bool:
        """
        Attempt to enqueue a task.
        Returns True if successful, False if the queue is full.
        """
        try:
            self._queue.put(task, block=block, timeout=timeout)
            return True
        except Full:
            return False

    def get(
        self,
        block: bool = True,
        timeout: Optional[float] = None,
    ) -> CrawlTask | None:
        """
        Attempt to dequeue a task.
        Returns None if the queue is empty.
        """
        try:
            return self._queue.get(block=block, timeout=timeout)
        except Empty:
            return None

    def task_done(self) -> None:
        self._queue.task_done()

    def join(self) -> None:
        self._queue.join()

    def qsize(self) -> int:
        return self._queue.qsize()

    def empty(self) -> bool:
        return self._queue.empty()

    def full(self) -> bool:
        return self._queue.full()

    @property
    def maxsize(self) -> int:
        return self._queue.maxsize