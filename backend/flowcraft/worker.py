from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, Queue

from flowcraft.config import get_settings
from flowcraft.database import SessionLocal
from flowcraft.engine.executor import safe_execute

log = logging.getLogger("flowcraft.worker")


class RunWorker:
    """In-process thread-pool worker. No Celery, no Redis — just a queue."""

    def __init__(self) -> None:
        self._queue: Queue[int] = Queue()
        self._executor: ThreadPoolExecutor | None = None
        self._stop = threading.Event()
        self._dispatcher: threading.Thread | None = None

    def start(self) -> None:
        settings = get_settings()
        self._executor = ThreadPoolExecutor(
            max_workers=settings.worker_threads, thread_name_prefix="fc-worker"
        )
        self._stop.clear()
        self._dispatcher = threading.Thread(target=self._loop, name="fc-dispatch", daemon=True)
        self._dispatcher.start()
        log.info("worker started with %s threads", settings.worker_threads)

    def stop(self) -> None:
        self._stop.set()
        if self._dispatcher:
            self._dispatcher.join(timeout=2)
        if self._executor:
            self._executor.shutdown(wait=False, cancel_futures=True)
        log.info("worker stopped")

    def enqueue(self, run_id: int) -> None:
        self._queue.put(run_id)

    def _loop(self) -> None:
        assert self._executor is not None
        while not self._stop.is_set():
            try:
                run_id = self._queue.get(timeout=0.5)
            except Empty:
                continue
            self._executor.submit(self._run_one, run_id)

    def _run_one(self, run_id: int) -> None:
        db = SessionLocal()
        try:
            safe_execute(db, run_id)
        finally:
            db.close()


# Module singleton — main.py wires it up on startup.
worker = RunWorker()