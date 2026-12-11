"""IPO module API: the IPO list with GMP, one IPO in depth, the cross-IPO study, and every way of adding data (sites, X, paste)."""
from __future__ import annotations

import asyncio
import time
from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes_fund import clean, get_fund_provider, load_fundamentals
from app.config import get_settings
from app.data import jobs
from app.data.db import get_session
from app.data.models import Ipo, IpoGmp, IpoNews, IpoPost
from app.deps import _session_ctx, get_router
from app.ipo import analysis as an
from app.ipo import posts as po
from app.ipo import service as svc
from app.ipo import sources as src
from app.swing import collector as col
from app.swing import ingest as ing

router = APIRouter()


def _ipo(db: Session, ipo_id: int) -> Ipo:
    i = db.get(Ipo, ipo_id)
    if i is None:
        raise HTTPException(404, "Unknown IPO.")
    return i


@router.get("/ipo/overview")
def overview(years: int = Query(2, ge=1, le=5), db: Session = Depends(get_session)) -> dict:
    cutoff = (date.today() - timedelta(days=365 * years)).isoformat()
    rows = an.all_rows(db)
    current = [r for r in rows if r["status"] in ("upcoming", "open", "closed")]
    for r in current:
        r["gmp_series"] = svc.gmp_series(db, r["id"])["combined"]
    current.sort(key=lambda r: (r["open_date"] or "9999"))
    listed = sorted((r for r in rows if r["status"] == "listed" and (r["listing_date"] or r["close_date"] or "") >= cutoff), key=lambda r: r["listing_date"] or r["close_date"] or "", reverse=True)
    cov = {"ipos": len(rows), "listed": len(listed), "linked": sum(1 for r in listed if r["symbol"]), "with_prices": sum(1 for r in listed if r["listing_open"] is not None),
           "with_gmp": sum(1 for r in listed if r["gmp_final"] is not None), "with_news": sum(1 for r in listed if r["news_n"]), "with_posts": sum(1 for r in listed if r["posts_n"]),
           "posts": db.query(IpoPost).count(), "news": db.query(IpoNews).count(), "gmp_readings": db.query(IpoGmp).count()}
    return clean({"current": current, "listed": listed, "coverage": cov, "x": col.status(), "x_enabled": get_settings().ipo_x_enabled})


@router.get("/ipo/study")
def study(years: int = Query(2, ge=1, le=5), segment: str = Query("all", pattern="^(all|mainboard|sme)$"), db: Session = Depends(get_session)) -> dict:
    cutoff = (date.today() - timedelta(days=365 * years)).isoformat()
    rows = [r for r in an.all_rows(db) if (r["listing_date"] or r["close_date"] or "") >= cutoff and (segment == "all" or r["segment"] == segment)]
    out = an.study(rows)
    out["points"] = [{k: r.get(k) for k in ("id", "name", "segment", "listing_gain", "gmp_pct", "subscription", "buzz", "news_n", "posts_n", "after_20", "now_vs_listing", "listing_date")}
                     for r in rows if r["status"] == "listed" and r.get("listing_gain") is not None]
    return clean(out)


@router.get("/ipo/collector/status")
def x_status() -> dict:
    return {**col.status(), "x_enabled": get_settings().ipo_x_enabled}


@router.post("/ipo/collector/run", status_code=202)
async def x_run(db: Session = Depends(get_session)) -> dict:
    """Search X for the IPO that most needs it (one search page, with the swing module's safety limits)."""
    target = svc.next_x_target(db)
    if target is None:
        return {"ok": True, "skipped": True, "message": "Every IPO has been searched recently."}
    ipo, q = target
    ipo_id = ipo.id

    def handle(posts: list[dict[str, Any]], now: int) -> dict[str, Any]:
        return {"ipo": ipo.name, **po.ingest(db, posts, "browser", ipo_id, now)}

    async with jobs.tracked(_session_ctx, "ipo_x", ipo.name[:30]) as progress:
        progress(None, f"Searching X for {ipo.name} (about a minute)")
        out = await col.run_collect(db, url=svc.search_url(q), handler=handle, allow_empty=True, force_interval=False)
    if out.get("ok"):
        ipo.x_searched_at = int(time.time())
        db.commit()
    out["ipo"] = ipo.name
    return clean(out)


@router.get("/ipo/sources/check")
async def check_sources(db: Session = Depends(get_session)) -> dict:
    """Fetch every configured website and say how many IPOs / GMP rows could be read (nothing is stored)."""
    lists = await src.pull("list")
    gmps = await src.pull("gmp")
    return {"list": lists["report"], "gmp": gmps["report"], "sample_list": [r for _, r in lists["rows"][:3]], "sample_gmp": [r for _, r in gmps["rows"][:3]]}


@router.post("/ipo/sync")
async def sync(db: Session = Depends(get_session)) -> dict:
    async with jobs.tracked(_session_ctx, "ipo_sync") as progress:
        progress(0.05, "Reading the IPO calendars")
        a = await svc.sync_lists(db)
        progress(0.55, "Reading today's GMP")
        b = await svc.sync_gmp(db)
        progress(0.9, "Linking IPOs to their stocks")
        return {"lists": a, "gmp": b, "linked": svc.link_symbols(db)}


async def run_backfill(db: Session, r, budget: int, years: int, progress=None) -> dict:  # type: ignore[no-untyped-def]
    """One time-boxed batch of history filling. `progress(p, message)` is told how far it got."""
    t0 = time.monotonic()
    cutoff = (date.today() - timedelta(days=365 * years)).isoformat()
    svc.link_symbols(db)
    todo = [i for i in db.scalars(select(Ipo)) if svc.status_of(i) == "listed" and (i.listing_date or i.close_date or "") >= cutoff]
    todo.sort(key=lambda i: i.listing_date or "", reverse=True)
    done_prices = done_news = errors = 0
    for k, i in enumerate(todo):
        if time.monotonic() - t0 > budget:
            break
        if progress:
            progress(k / max(len(todo), 1), f"{k + 1} of {len(todo)}: {i.name[:40]}")
        if i.symbol and svc.track(db, i).empty:
            df = await svc.ensure_track(db, r, i)
            done_prices += int(not df.empty)
        if not i.news_fetched_at:
            try:
                await svc.fetch_news(db, i)
                done_news += 1
                await asyncio.sleep(1.5)                                  # Google News allows about 10 requests a minute
            except Exception:  # noqa: BLE001  (rate limit or network: try again next batch)
                errors += 1
                i.news_fetched_at = 0
    remaining_news = sum(1 for i in todo if not i.news_fetched_at)
    remaining_prices = sum(1 for i in todo if i.symbol and svc.track(db, i).empty)
    return {"ipos": len(todo), "prices_added": done_prices, "news_fetched": done_news, "errors": errors, "remaining_news": remaining_news, "remaining_prices": remaining_prices,
            "done": remaining_news == 0 and remaining_prices == 0, "seconds": round(time.monotonic() - t0, 1)}


@router.post("/ipo/backfill")
async def backfill(budget: int = Query(40, ge=5, le=120), years: int = Query(2, ge=1, le=5), until_done: bool = Query(False), db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    """Fill history for listed IPOs of the last `years`: stock link, prices, news. By default one time-boxed batch; with until_done it keeps going (up to 20 minutes) with a progress bar."""
    async with jobs.tracked(_session_ctx, "ipo_backfill") as progress:
        progress(0.01, "Starting")
        out = await run_backfill(db, r, budget, years, progress)
        t0 = time.monotonic()
        while until_done and not out["done"] and time.monotonic() - t0 < 1200 and (out["prices_added"] + out["news_fetched"]) > 0:
            total = max(out["ipos"] * 2, 1)
            progress(1 - (out["remaining_news"] + out["remaining_prices"]) / total, f"{out['remaining_news']} news and {out['remaining_prices']} price histories left")
            out = await run_backfill(db, r, budget, years, progress)
        return out


@router.get("/ipo/{ipo_id}")
async def detail(ipo_id: int, db: Session = Depends(get_session)) -> dict:
    i = _ipo(db, ipo_id)
    df = svc.track(db, i)
    r = an.row(db, i, df)
    gm = svc.gmp_series(db, i.id, i.price_hi)
    price = [{"day": d, "o": float(o), "c": float(c)} for d, o, c in zip(df["day"], df["open"], df["close"], strict=True)] if not df.empty else []
    posts = db.scalars(select(IpoPost).where(IpoPost.ipo_id == i.id).order_by(IpoPost.posted_at.desc()).limit(60)).all()
    news = db.scalars(select(IpoNews).where(IpoNews.ipo_id == i.id).order_by(IpoNews.published_at.desc()).limit(40)).all()
    fund = None
    if i.symbol:
        try:
            from app.data.analysis import fundamentals_view
            v = fundamentals_view(db, i.symbol, None, None, None, None)
            fund = {k: v[k] for k in ("sector", "ratios", "piotroski", "altman", "stale_days", "notes")} if v else None
        except Exception:  # noqa: BLE001
            fund = None
    return clean({"ipo": r, "gmp": gm, "subscription": svc.subscription(db, i), "daily": svc.daily_counts(db, i.id), "price": price, "sources": __import__("json").loads(i.sources or "[]"), "notes": i.notes,
                  "posts": [{"handle": p.handle, "posted_at": p.posted_at, "text": p.text, "url": p.url, "gmp": p.gmp, "sentiment": p.sentiment} for p in posts],
                  "news": [{"title": n.title, "url": n.url, "source": n.source, "published_at": n.published_at, "sentiment": n.sentiment} for n in news],
                  "fundamentals": fund, "window": list(an.buzz_window(i))})


@router.post("/ipo/{ipo_id}/refresh")
async def refresh(ipo_id: int, db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    i = _ipo(db, ipo_id)
    out: dict[str, Any] = {}
    async with jobs.tracked(_session_ctx, "ipo_refresh", i.name[:30]) as progress:
        if not i.symbol:
            progress(0.05, "Finding the stock")
            i.symbol = svc.resolve_symbol(i.key)
            db.commit()
        if i.symbol:
            progress(0.2, "Fetching prices since listing")
            out["prices"] = int(not (await svc.ensure_track(db, r, i)).empty)
            progress(0.5, "Fetching company numbers")
            try:
                await load_fundamentals(db, get_fund_provider(), i.symbol)
                out["fundamentals"] = True
            except Exception as e:  # noqa: BLE001
                out["fundamentals"] = False
                out["fundamentals_error"] = str(e)[:120]
        progress(0.8, "Fetching news")
        try:
            out["news"] = await svc.fetch_news(db, i)
        except Exception as e:  # noqa: BLE001
            out["news_error"] = str(e)[:120]
    return out


class IpoPatch(BaseModel):
    symbol: str | None = Field(None, max_length=32)
    notes: str | None = Field(None, max_length=2000)
    listing_date: str | None = None
    sub_total: float | None = None
    sub_retail: float | None = None
    sub_nii: float | None = None
    sub_qib: float | None = None
    price_hi: float | None = Field(None, gt=0)


@router.patch("/ipo/{ipo_id}")
def patch(ipo_id: int, body: IpoPatch, db: Session = Depends(get_session)) -> dict:
    i = _ipo(db, ipo_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if k == "symbol":
            v = (v or "").strip().upper() or None
        if k == "listing_date" and v:
            try:
                date.fromisoformat(v)
            except ValueError:
                raise HTTPException(422, "listing_date must look like 2025-01-31") from None
        setattr(i, k, v)
    db.commit()
    return {"id": i.id, "symbol": i.symbol}


class PostsBody(BaseModel):
    source: str = "paste"
    items: list[dict[str, Any]] | None = Field(None, max_length=1000)
    text: str | None = Field(None, max_length=400_000)
    ipo_id: int | None = None


@router.post("/ipo/ingest")
async def ingest_posts(body: PostsBody, request: Request, db: Session = Depends(get_session)) -> dict:
    """Posts about IPOs from the Chrome extension (on X search pages), the browser collector, or pasted CSV/JSON."""
    token = get_settings().swing_ingest_token
    if token and request.headers.get("X-QL-Token") != token:
        raise HTTPException(401, "Wrong or missing secret (SWING_INGEST_TOKEN).")
    if body.ipo_id is not None:
        _ipo(db, body.ipo_id)
    try:
        items = body.items if body.items is not None else ing.parse_csv(body.text or "")
    except (ing.IngestError, ValueError) as e:
        raise HTTPException(422, str(e)) from e
    return po.ingest(db, items, body.source, body.ipo_id)


class GmpBody(BaseModel):
    ipo_id: int | None = None
    day: str | None = None
    gmp: float | None = None
    text: str | None = Field(None, max_length=100_000)


@router.post("/ipo/gmp")
def add_gmp(body: GmpBody, db: Session = Depends(get_session)) -> dict:
    """One reading (ipo_id, day, gmp) or pasted lines 'IPO name, date, gmp' (history from any source you trust)."""
    added = 0
    if body.text:
        from app.ipo import parse as P
        for ln in po.parse_gmp_lines(body.text):
            key = P.norm_name(ln["name"])
            ipo = next((i for i in db.scalars(select(Ipo)) if P.same_company(i.key, key)), None)
            if ipo is None:
                continue
            added += int(svc.add_gmp(db, ipo.id, ln["day"], ln["gmp"], "manual", "manual"))
        db.commit()
        return {"added": added}
    if body.ipo_id is None or body.gmp is None:
        raise HTTPException(422, "Send ipo_id and gmp (and optionally day), or text lines.")
    _ipo(db, body.ipo_id)
    day = body.day or date.today().isoformat()
    try:
        date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "day must look like 2025-01-31") from None
    svc.add_gmp(db, body.ipo_id, day, body.gmp, "manual", "manual")
    db.commit()
    return {"added": 1}


class SubBody(BaseModel):
    ipo_id: int | None = None
    day: str | None = None
    retail: float | None = None
    nii: float | None = None
    qib: float | None = None
    total: float | None = None
    text: str | None = Field(None, max_length=100_000)


@router.post("/ipo/subscription")
def add_subscription(body: SubBody, db: Session = Depends(get_session)) -> dict:
    """Subscription (times) by category: fields for one IPO and day, or pasted lines 'IPO name, date, retail, nii, qib, total'."""
    from app.ipo import parse as P
    added = 0
    if body.text:
        for ln in po.parse_sub_lines(body.text):
            key = P.norm_name(ln["name"])
            ipo = next((i for i in db.scalars(select(Ipo)) if P.same_company(i.key, key)), None)
            if ipo is None:
                continue
            for c in svc.SUB_CATS:
                if ln.get(c) is not None:
                    svc.add_sub(db, ipo, ln["day"], c, ln[c], "manual")
                    added += 1
        db.commit()
        return {"added": added}
    if body.ipo_id is None:
        raise HTTPException(422, "Send ipo_id with at least one of retail, nii, qib, total, or paste text lines.")
    ipo = _ipo(db, body.ipo_id)
    day = body.day or date.today().isoformat()
    try:
        date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "day must look like 2025-01-31") from None
    for c in svc.SUB_CATS:
        v = getattr(body, c)
        if v is not None:
            svc.add_sub(db, ipo, day, c, v, "manual")
            added += 1
    db.commit()
    return {"added": added}
