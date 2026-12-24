from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timedelta, timezone

from croniter import croniter
from sqlalchemy import or_

from flowcraft.config import get_settings
from flowcraft.database import SessionLocal
from flowcraft.models import Run, RunStatus, Schedule
from flowcraft.worker import worker

log = logging.getLogger("flowcraft.scheduler")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def compute_next(cron: str, base: datetime | None = None) -> datetime:
    base = base or _now()
    itr = croniter(cron, base)
    nxt = itr.get_next(datetime)
    # croniter may return aware; normalize to naive UTC for SQLite.
    if nxt.tzinfo is not None:
        nxt = nxt.astimezone(timezone.utc).replace(tzinfo=None)
    return nxt


class Scheduler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._worker_id = f"sched-{uuid.uuid4().hex[:8]}"

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="fc-scheduler", daemon=True)
        self._thread.start()
        log.info("scheduler started as %s", self._worker_id)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _loop(self) -> None:
        settings = get_settings()
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("scheduler tick failed")
            self._stop.wait(settings.scheduler_poll_seconds)

    def tick(self) -> int:
        """Claim due schedules with a lock column (SKIP LOCKED vibes for SQLite).
        Returns how many runs were enqueued.
        """
        settings = get_settings()
        now = _now()
        stale_before = now - timedelta(seconds=settings.schedule_lock_seconds)
        enqueued = 0

        db = SessionLocal()
        try:
            due = (
                db.query(Schedule)
                .filter(
                    Schedule.enabled.is_(True),
                    Schedule.next_run_at.is_not(None),
                    Schedule.next_run_at <= now,
                    or_(
                        Schedule.locked_at.is_(None),
                        Schedule.locked_at < stale_before,
                    ),
                )
                .all()
            )

            for sched in due:
                # Re-check + claim atomically-ish: update only if still unlocked.
                claimed = (
                    db.query(Schedule)
                    .filter(
                        Schedule.id == sched.id,
                        Schedule.enabled.is_(True),
                        Schedule.next_run_at <= now,
                        or_(
                            Schedule.locked_at.is_(None),
                            Schedule.locked_at < stale_before,
                        ),
                    )
                    .update(
                        {
                            Schedule.locked_at: now,
                            Schedule.locked_by: self._worker_id,
                        },
                        synchronize_session=False,
                    )
                )
                db.commit()
                if not claimed:
                    continue  # someone else grabbed it

                db.refresh(sched)
                # Advance next_run BEFORE firing so a crash can't double-fire.
                try:
                    # Always step forward from *now* so a late tick can't leave
                    # next_run_at still in the past (and double-fire next loop).
                    nxt = compute_next(sched.cron, now)
                    while nxt <= now:
                        nxt = compute_next(sched.cron, nxt)
                    sched.next_run_at = nxt
                except Exception:
                    # Bad cron — disable rather than hammer.
                    sched.enabled = False
                    sched.locked_at = None
                    sched.locked_by = None
                    db.commit()
                    continue

                sched.last_run_at = now
                run = Run(
                    workflow_id=sched.workflow_id,
                    status=RunStatus.queued,
                    trigger_type="schedule",
                    trigger_payload='{"schedule_id": %d}' % sched.id,
                )
                db.add(run)
                # Release lock after we've moved next_run_at forward.
                sched.locked_at = None
                sched.locked_by = None
                db.commit()
                db.refresh(run)
                worker.enqueue(run.id)
                enqueued += 1
                log.info("schedule %s fired run %s", sched.id, run.id)
        finally:
            db.close()
        return enqueued


scheduler = Scheduler()