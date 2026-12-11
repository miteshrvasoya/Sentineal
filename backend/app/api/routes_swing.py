"""Swing module API: capture (extension, browser collector, paste), feed, leaderboard, author pages, stock mentions."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes_fund import clean
from app.config import get_settings
from app.data import jobs
from app.data.db import get_session
from app.data.models import CallOutcome, JobRecord, Signal, SignalAuthor, SignalCall
from app.deps import _session_ctx, get_router
from app.swing import collector as col
from app.swing import ingest as ing
from app.swing import service as svc
from app.swing import stats

router = APIRouter()


class IngestBody(BaseModel):
    source: str = "paste"
    items: list[dict[str, Any]] | None = Field(None, max_length=1000)
    text: str | None = Field(None, max_length=400_000)


@router.post("/swing/ingest")
async def swing_ingest(body: IngestBody, request: Request, db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    token = get_settings().swing_ingest_token
    if token and request.headers.get("X-QL-Token") != token:
        raise HTTPException(401, "Wrong or missing secret (SWING_INGEST_TOKEN).")
    try:
        items = body.items if body.items is not None else ing.parse_csv(body.text or "")
        res = ing.ingest(db, items, body.source)
    except (ing.IngestError, ValueError) as e:
        raise HTTPException(422, str(e)) from e
    if res["calls"]:
        res.update(await svc.after_ingest(db, r))
    return res


@router.get("/swing/overview")
def overview(h: int = Query(10, ge=1, le=20), db: Session = Depends(get_session)) -> dict:
    if h not in (1, 3, 5, 10, 20):
        raise HTTPException(422, "h must be one of 1, 3, 5, 10, 20")
    return clean(svc.overview(db, h))


@router.get("/swing/feed")
def feed(limit: int = Query(60, ge=1, le=300), symbol: str | None = None, author: str | None = None, scored_only: bool = False, db: Session = Depends(get_session)) -> list[dict]:
    rows = stats.rows_from_db(db)
    if symbol:
        rows = [r for r in rows if r["symbol"] == symbol.upper()]
    if author:
        rows = [r for r in rows if r["author"] == author.lower().lstrip("@")]
    if scored_only:
        rows = [r for r in rows if r["status"] == "ok"]
    rows.sort(key=lambda r: -r["posted_at"])
    return clean([svc.feed_row(r) for r in rows[:limit]])


@router.get("/swing/mine")
def mine(days: int = Query(7, ge=1, le=60), db: Session = Depends(get_session)) -> dict:
    return clean(svc.my_mentions(db, days))


@router.get("/swing/author/{handle}")
def author(handle: str, h: int = Query(10), db: Session = Depends(get_session)) -> dict:
    out = svc.author_page(db, handle, h)
    if out is None:
        raise HTTPException(404, f"No captured posts from @{handle}.")
    return clean(out)


@router.get("/swing/stock/{symbol}")
def stock(symbol: str, h: int = Query(10), db: Session = Depends(get_session)) -> dict:
    return clean(svc.stock_mentions(db, symbol, h))


class AuthorPatch(BaseModel):
    tracked: bool


@router.patch("/swing/author/{handle}")
def patch_author(handle: str, body: AuthorPatch, db: Session = Depends(get_session)) -> dict:
    a = db.query(SignalAuthor).filter(SignalAuthor.handle == handle.lower().lstrip("@")).first()
    if a is None:
        raise HTTPException(404, "unknown author")
    a.tracked = int(body.tracked)
    db.commit()
    return {"handle": a.handle, "tracked": bool(a.tracked)}


@router.delete("/swing/author/{handle}")
def delete_author(handle: str, db: Session = Depends(get_session)) -> dict:
    """Delete everything stored about an account: posts, extracted calls and outcomes."""
    a = db.query(SignalAuthor).filter(SignalAuthor.handle == handle.lower().lstrip("@")).first()
    if a is None:
        raise HTTPException(404, "unknown author")
    sig_ids = [i for (i,) in db.query(Signal.id).filter(Signal.author_id == a.id)]
    call_ids = [i for (i,) in db.query(SignalCall.id).filter(SignalCall.signal_id.in_(sig_ids))] if sig_ids else []
    if call_ids:
        db.query(CallOutcome).filter(CallOutcome.call_id.in_(call_ids)).delete(synchronize_session=False)
        db.query(SignalCall).filter(SignalCall.id.in_(call_ids)).delete(synchronize_session=False)
    if sig_ids:
        db.query(Signal).filter(Signal.id.in_(sig_ids)).delete(synchronize_session=False)
    db.delete(a)
    db.commit()
    return {"deleted": a.handle, "posts": len(sig_ids), "calls": len(call_ids)}


@router.post("/swing/recompute")
async def recompute(full: bool = False, db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    async with jobs.tracked(_session_ctx, "swing_recompute") as progress:
        if full:
            progress(0.1, "Re-reading every post")
            ing.reextract(db)
        progress(0.4, "Fetching prices and scoring calls")
        return await svc.after_ingest(db, r, full=full)


class BrowserReport(BaseModel):
    task_id: str
    ok: bool = False
    blocked: bool = False
    reason: str | None = None
    detail: str | None = None
    seen: int = 0
    posts: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)


def _token_ok(request: Request) -> None:
    token = get_settings().swing_ingest_token
    if token and request.headers.get("X-QL-Token") != token:
        raise HTTPException(401, "Wrong or missing secret (SWING_INGEST_TOKEN).")


@router.get("/swing/browser/next")
def browser_next(request: Request, db: Session = Depends(get_session)) -> dict:
    """Polled by the Chrome extension: the next page to open in YOUR browser, under the same safety limits as the other collector."""
    _token_ok(request)
    return col.browser_next(db)


@router.post("/swing/browser/report")
async def browser_report(body: BrowserReport, request: Request, db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    _token_ok(request)
    out = col.browser_report(db, body.task_id, body.model_dump(exclude={"task_id"}))
    if out.get("calls"):
        out.update(await svc.after_ingest(db, r))
    return out


@router.get("/swing/collector/status")
def collector_status() -> dict:
    return col.status()


@router.post("/swing/collector/run", status_code=202)
async def collector_run(db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    """Run one polite collection now (as a background job). It still refuses to run while paused after a block."""
    running = db.query(JobRecord).filter(JobRecord.kind == "swing_collect", JobRecord.status.in_(("queued", "running"))).first()
    if running:
        return jobs.job_dict(running)
    jid = jobs.create_job(_session_ctx, "swing_collect", "")

    async def work(progress):  # type: ignore[no-untyped-def]
        progress(None, "Opening the browser and reading your List (about a minute)")
        with _session_ctx() as s:
            out = await col.run_collect(s, force_interval=True)
            if out.get("calls"):
                out.update(await svc.after_ingest(s, r))
        return out
    jobs.spawn_async(_session_ctx, jid, work)
    return jobs.job_dict(db.get(JobRecord, jid))


@router.post("/swing/collector/forget-session")
def forget_session() -> dict:
    col.forget_session()
    return {"forgotten": True}
