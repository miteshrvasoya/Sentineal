"""Tiny in-process job manager (no extra service). State lives in the `jobs` table so it survives page reloads."""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Callable
from typing import Any

from app.data.models import JobRecord

log = logging.getLogger("quantlens.jobs")
_tasks: set[asyncio.Task] = set()   # keep references so tasks are not garbage collected mid-run


def create_job(db_factory: Callable, kind: str, symbol: str = "") -> str:  # type: ignore[type-arg]
    jid = uuid.uuid4().hex[:12]
    with db_factory() as db:
        db.add(JobRecord(id=jid, kind=kind, symbol=symbol, status="queued", created=int(time.time())))
        db.commit()
    return jid


def _update(db_factory: Callable, jid: str, **fields: Any) -> None:  # type: ignore[type-arg]
    if "detail" in fields:
        fields["detail"] = (fields["detail"] or "")[:160]
    with db_factory() as db:
        j = db.get(JobRecord, jid)
        if j:
            for k, v in fields.items():
                setattr(j, k, v)
            db.commit()


LABELS = {
    "discover_load": "Loading stocks for ideas", "model_run": "Running forecast models", "swing_collect": "Reading X (swing calls)", "ipo_sync": "Updating IPOs and GMP",
    "ipo_backfill": "Filling IPO history", "ipo_x": "Searching X for an IPO", "ipo_refresh": "Refreshing an IPO", "broker_sync": "Syncing Angel One holdings",
    "portfolio_refresh": "Refreshing prices for your stocks", "swing_recompute": "Re-reading swing posts and prices", "family_sync": "Syncing family holdings", "pulse_refresh": "Reading market news", "refresh_all": "Updating prices, news and IPOs",
}


def label_of(kind: str) -> str:
    if kind.startswith("sched:"):
        return "Scheduled: " + kind[6:].replace("_", " ")
    return LABELS.get(kind, kind.replace("_", " "))


def job_dict(j: JobRecord) -> dict[str, Any]:
    dur = None if j.started is None else (j.finished or int(time.time())) - j.started
    return {"id": j.id, "kind": j.kind, "label": label_of(j.kind), "detail": j.detail or "", "symbol": j.symbol, "status": j.status, "progress": round(j.progress, 3), "created": j.created,
            "started": j.started, "finished": j.finished, "duration_s": dur, "error": j.error or None,
            "result": json.loads(j.result) if j.result else None}


async def run_job(db_factory: Callable, jid: str, fn: Callable[[Callable[[float], None]], dict[str, Any]]) -> None:  # type: ignore[type-arg]
    """Run blocking `fn(progress)` in a worker thread and record status, progress, result or error."""
    _update(db_factory, jid, status="running", started=int(time.time()))

    def progress(p: float | None = None, message: str | None = None) -> None:
        f: dict[str, Any] = {} if p is None else {"progress": min(0.99, max(0.0, p))}
        if message:
            f["detail"] = message
        if f:
            _update(db_factory, jid, **f)
    try:
        result = await asyncio.to_thread(fn, progress)
        _update(db_factory, jid, status="done", progress=1.0, finished=int(time.time()), result=json.dumps(result, default=float))
    except Exception as e:  # noqa: BLE001
        log.exception("job %s failed", jid)
        _update(db_factory, jid, status="failed", finished=int(time.time()), error=f"{type(e).__name__}: {e}"[:500])


def spawn(db_factory: Callable, jid: str, fn: Callable) -> asyncio.Task:  # type: ignore[type-arg]
    t = asyncio.create_task(run_job(db_factory, jid, fn))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return t


async def run_async_job(db_factory: Callable, jid: str, fn: Callable[[Callable[[float], None]], Any]) -> None:  # type: ignore[type-arg]
    """Like run_job, but `fn(progress)` is a coroutine function (network work that must stay on the event loop)."""
    _update(db_factory, jid, status="running", started=int(time.time()))

    def progress(p: float | None = None, message: str | None = None) -> None:
        f: dict[str, Any] = {} if p is None else {"progress": min(0.99, max(0.0, p))}
        if message:
            f["detail"] = message
        if f:
            _update(db_factory, jid, **f)
    try:
        result = await fn(progress)
        _update(db_factory, jid, status="done", progress=1.0, finished=int(time.time()), result=json.dumps(result, default=float))
    except Exception as e:  # noqa: BLE001
        log.exception("job %s failed", jid)
        _update(db_factory, jid, status="failed", finished=int(time.time()), error=f"{type(e).__name__}: {e}"[:500])


def spawn_async(db_factory: Callable, jid: str, fn: Callable) -> asyncio.Task:  # type: ignore[type-arg]
    t = asyncio.create_task(run_async_job(db_factory, jid, fn))
    _tasks.add(t)
    t.add_done_callback(_tasks.discard)
    return t


class tracked:  # noqa: N801  (used like a function: `async with jobs.tracked(...) as progress`)
    """Make an ordinary request that takes a while visible on the progress bars, without changing what it returns.

        async with jobs.tracked(_session_ctx, "ipo_sync") as progress:
            progress(0.3, "Reading GMP")
            ...
    A job that fails is recorded as failed and the exception continues to the caller."""

    def __init__(self, db_factory: Callable, kind: str, symbol: str = "") -> None:  # type: ignore[type-arg]
        self.db_factory, self.kind, self.symbol, self.jid = db_factory, kind, symbol, ""

    async def __aenter__(self) -> Callable[..., None]:
        self.jid = create_job(self.db_factory, self.kind, self.symbol)
        _update(self.db_factory, self.jid, status="running", started=int(time.time()))

        def progress(p: float | None = None, message: str | None = None) -> None:
            f: dict[str, Any] = {}
            if p is not None:
                f["progress"] = min(0.99, max(0.0, p))
            if message:
                f["detail"] = message
            if f:
                _update(self.db_factory, self.jid, **f)
        return progress

    async def __aexit__(self, et, ev, tb) -> bool:  # type: ignore[no-untyped-def]
        if et is None:
            _update(self.db_factory, self.jid, status="done", progress=1.0, finished=int(time.time()))
        else:
            _update(self.db_factory, self.jid, status="failed", finished=int(time.time()), error=f"{et.__name__}: {ev}"[:500])
        return False


def active(db, recent_s: int = 12) -> list[dict[str, Any]]:  # type: ignore[no-untyped-def]
    """Jobs to show on the progress bars: running ones, plus ones that finished a moment ago (so a quick job is still seen)."""
    from sqlalchemy import or_, select
    now = int(time.time())
    q = select(JobRecord).where(or_(JobRecord.status.in_(("queued", "running")), JobRecord.finished >= now - recent_s)).where(JobRecord.created >= now - 6 * 3600).order_by(JobRecord.created)
    return [job_dict(j) for j in db.scalars(q)]


def reap(db_factory: Callable) -> int:  # type: ignore[type-arg]
    """At start-up, jobs left 'running' by a previous process can never finish: mark them failed so they do not show forever."""
    with db_factory() as db:
        rows = db.query(JobRecord).filter(JobRecord.status.in_(("queued", "running"))).all()
        for j in rows:
            j.status, j.finished, j.error = "failed", int(time.time()), "interrupted (the app was restarted)"
        db.commit()
        return len(rows)
