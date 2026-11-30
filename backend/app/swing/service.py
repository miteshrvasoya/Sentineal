"""Glue between the swing tables and the API: price fetching after capture, feed rows, author pages, stock mentions."""
from __future__ import annotations

import time
from collections import defaultdict
from datetime import date
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models import Price, Signal, SignalAuthor, SignalCall
from app.swing import events, stats

STALE_DAYS = 4


async def after_ingest(db: Session, router, full: bool = False) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """Fetch prices for stocks that were called (and benchmarks), then score calls. Failure to fetch never loses captured posts."""
    from sqlalchemy import func

    from app.data.ingest import backfill_many
    syms = sorted({s for (s,) in db.query(SignalCall.symbol).distinct()} | set(events.BENCHES.values()))
    today = date.today()
    need = []
    for sym in syms:
        n, last = db.execute(select(func.count(), func.max(Price.ts)).where(Price.symbol == sym, Price.interval == "1d")).one()
        fresh = last is not None and (today - date.fromtimestamp(last)).days <= STALE_DAYS
        if n < 120 or not fresh:
            need.append(sym)
    problems: list[str] = []
    if need:
        try:
            res = await backfill_many(db, router, need, "1d")
            problems = [x["symbol"] for x in res if not x.get("ok")]
        except Exception:  # noqa: BLE001
            problems = need
    scored = events.compute_all(db, only_stale=not full)
    return {"scored": scored["computed"], "price_problems": [p for p in problems if p not in events.BENCHES.values()]}


def _pnl(r: dict[str, Any]) -> float | None:
    if r.get("entry_px") and r.get("last_close"):
        s = 1 if r["direction"] == "bull" else -1
        return float(s * (r["last_close"] / r["entry_px"] - 1))
    return None


def feed_row(r: dict[str, Any]) -> dict[str, Any]:
    why = stats.exclusion_reason(r, official=True) if r["status"] != "pending" else "waiting for prices"
    return {"call_id": r["call_id"], "author": r["author"], "posted_at": r["posted_at"], "text": r["text"][:280], "url": r["url"], "symbol": r["symbol"], "direction": r["direction"],
            "entry_lo": r["entry_lo"], "entry_hi": r["entry_hi"], "target": r["target"], "stop": r["stop"], "confidence": r["confidence"], "retrospective": r["retrospective"],
            "source": r["source"], "status": r["status"], "entry_date": r.get("entry_date"), "entry_px": r.get("entry_px"), "last_close": r.get("last_close"), "pnl": _pnl(r),
            "hit": r.get("hit"), "days_to_hit": r.get("days_to_hit"), "sessions": r.get("sessions_since_entry"), "window": r.get("window"), "r5": r.get("r5"), "r10": r.get("r10"),
            "cap_bucket": r.get("cap_bucket"), "flags": sorted(set(r.get("flags", [])) | set(r.get("call_flags", []))), "excluded_because": why}


def overview(db: Session, h: int = 10) -> dict[str, Any]:
    rows = [r for r in stats.rows_from_db(db) if r["tracked"]]
    rep = stats.author_report(rows, h)
    names = {a.handle: a.display_name for a in db.scalars(select(SignalAuthor))}
    for r in rep:
        r["display_name"] = names.get(r["author"], "")
    by_cap: dict[str, Any] = {}
    for cap in ("large_mid", "small", "micro"):
        sub = [r for r in rows if r.get("cap_bucket") == cap]
        if sub:
            by_cap[cap] = stats.overall(sub, h)
    scored = [r for r in rows if r["status"] == "ok"]
    by_source: dict[str, int] = defaultdict(int)
    for sg in db.scalars(select(Signal)):
        by_source[sg.source] += 1
    return {"horizon": h, "counts": {"authors": db.query(SignalAuthor).filter(SignalAuthor.tracked == 1).count(), "posts": db.query(Signal).count(), "calls": len(rows), "scored": len(scored),
                                     "retrospective_calls": sum(1 for r in rows if r["retrospective"]), "pending": sum(1 for r in rows if r["status"] == "pending")},
            "overall": stats.overall(rows, h), "crowd": stats.crowd_signal(rows, h), "by_cap": by_cap, "leaderboard": rep, "by_source": dict(by_source),
            "min_events": stats.MIN_EVENTS}


def author_page(db: Session, handle: str, h: int = 10) -> dict[str, Any] | None:
    a = db.scalar(select(SignalAuthor).where(SignalAuthor.handle == handle.lower().lstrip("@")))
    if a is None:
        return None
    all_rows = [r for r in stats.rows_from_db(db) if r["tracked"] or r["author"] == a.handle]
    rep = next((r for r in stats.author_report(all_rows, h) if r["author"] == a.handle), None)
    mine = sorted((r for r in all_rows if r["author"] == a.handle), key=lambda r: -r["posted_at"])
    official = [r for r in mine if stats.exclusion_reason(r) is None]
    cl = stats.clusters(official, h)
    curve, tot = [], 0.0
    for c in cl:
        tot += c["x"]
        curve.append({"date": c["date"], "v": round(tot, 5)})
    by_cap = {}
    for cap in ("large_mid", "small", "micro"):
        sub = [r for r in mine if r.get("cap_bucket") == cap]
        if sub:
            by_cap[cap] = {"calls": len(sub), "included": sum(1 for r in sub if stats.exclusion_reason(r) is None)}
    posts = db.query(Signal).filter(Signal.author_id == a.id).count()
    kinds: dict[str, int] = defaultdict(int)
    for kind, in db.query(Signal.kind).filter(Signal.author_id == a.id):
        kinds[kind] += 1
    return {"handle": a.handle, "display_name": a.display_name, "tracked": bool(a.tracked), "report": rep, "calls": [feed_row(r) for r in mine[:200]], "curve": curve, "by_cap": by_cap,
            "posts": posts, "kinds": dict(kinds), "horizon": h}


def stock_mentions(db: Session, symbol: str, h: int = 10) -> dict[str, Any]:
    sym = symbol.upper()
    rows = [r for r in stats.rows_from_db(db) if r["symbol"] == sym]
    rows.sort(key=lambda r: -r["posted_at"])
    ok = [r for r in rows if r["status"] == "ok"]
    xs = [stats.excess(r, h) for r in ok if stats.excess(r, h) is not None]
    return {"symbol": sym, "mentions": [feed_row(r) for r in rows[:100]], "authors": len({r["author"] for r in rows}),
            "mean_excess": float(np.mean(xs)) if xs else None, "n_scored": len(xs),
            "recent_7d": sum(1 for r in rows if r["posted_at"] >= int(time.time()) - 7 * 86400)}


def my_mentions(db: Session, days: int = 7) -> dict[str, Any]:
    """Recent calls on stocks you own or watch: shown as information, never as a reason to act."""
    from app.portfolio import holding_symbols, tracked_symbols
    owned, tracked = set(holding_symbols(db)), set(tracked_symbols(db))
    cutoff = int(time.time()) - days * 86400
    rows = [r for r in stats.rows_from_db(db) if r["symbol"] in tracked and r["posted_at"] >= cutoff and r["tracked"] and r["kind"] == "call"]
    rows.sort(key=lambda r: -r["posted_at"])
    return {"days": days, "count": len(rows), "owned_count": sum(1 for r in rows if r["symbol"] in owned),
            "mentions": [{**feed_row(r), "owned": r["symbol"] in owned} for r in rows[:30]]}
