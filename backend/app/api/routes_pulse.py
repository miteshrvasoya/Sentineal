"""News impact: market-wide headlines, the themes they touch, and which stocks those themes may help or hurt."""
from __future__ import annotations

import time

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import portfolio as pf
from app.api.routes import get_watchlist
from app.api.routes_fund import clean
from app.data import jobs
from app.data.db import get_session
from app.deps import _session_ctx
from app.pulse import engine as eng

router = APIRouter()


def _mark(db: Session, out: dict) -> dict:
    owned, watch = set(pf.holding_symbols(db)), set(get_watchlist(db))
    for s in out["stocks"]:
        s["owned"] = s["symbol"] in owned
        s["watched"] = s["symbol"] in watch
    out["mine"] = [s for s in out["stocks"] if s["owned"] or s["watched"]]
    return out


@router.get("/pulse")
def get_pulse(days: int = Query(3, ge=1, le=14), top: int = Query(12, ge=3, le=50), db: Session = Depends(get_session)) -> dict:
    out = _mark(db, eng.impact(db, days))
    stocks = out.pop("stocks")
    out["benefit"] = [s for s in stocks if s["score"] > 0.12][:top]
    out["hurt"] = sorted((s for s in stocks if s["score"] < -0.12), key=lambda s: s["score"])[:top]
    out["mine"] = [s for s in out["mine"]]
    out["last_fetch"] = eng.last_fetch(db)
    out["stocks_scored"] = len(stocks)
    return clean(out)


@router.post("/pulse/refresh", status_code=200)
async def refresh(days: int = Query(3, ge=1, le=14), force: bool = False, db: Session = Depends(get_session)) -> dict:
    last = eng.last_fetch(db)
    if not force and last and time.time() - last < eng.MIN_REFRESH_S:
        return {"skipped": True, "message": "News was read less than 20 minutes ago.", "at": last}
    async with jobs.tracked(_session_ctx, "pulse_refresh") as progress:
        return await eng.refresh(db, days, progress=progress)


@router.get("/pulse/search")
async def search_pulse(q: str = Query(..., min_length=2, max_length=60), days: int = Query(3, ge=1, le=14), db: Session = Depends(get_session)) -> dict:
    """Type any company (or a sector word such as "pharma"): finds it, live if it is not in the bundled list, and shows how today's news affects it."""
    from app.search import search
    cfg = eng.load_config()
    rows = await search(q, 8, True)
    eng.remember(db, rows, cfg)
    out = eng.impact(db, days)
    by = {s["symbol"]: s for s in out["stocks"]}
    owned, watch = set(pf.holding_symbols(db)), set(get_watchlist(db))
    res = []
    for r in rows:
        sec = eng.sector_of(r["symbol"], r["name"], r.get("sector", ""), cfg)
        hit = by.get(r["symbol"])
        res.append({"symbol": r["symbol"], "name": r["name"], "sector": sec, "exchange": r.get("exchange", "NSE"), "live": r.get("source") == "live",
                    "scored": hit is not None, "stock": hit, "owned": r["symbol"] in owned, "watched": r["symbol"] in watch,
                    "tags": [{"tag": t, "weight": w, "meaning": cfg.tags.get(t, t)} for t, w in sorted(eng.stock_tags(r["symbol"], sec, cfg).items(), key=lambda x: -abs(x[1]))][:4]})
    sector_hit = next((k for k in cfg.sectors if k.lower() == q.strip().lower()), None)
    peers = [s for s in out["stocks"] if sector_hit and s["sector"] == sector_hit][:20]
    return clean({"query": q, "results": res, "sector": sector_hit, "sector_peers": peers, "drivers": [{"id": d["id"], "label": d["label"], "read": d["read"]} for d in out["drivers"][:6]]})


@router.get("/pulse/stock/{symbol}")
def stock_pulse(symbol: str, days: int = Query(3, ge=1, le=14), db: Session = Depends(get_session)) -> dict:
    sym = symbol.upper()
    out = eng.impact(db, days)
    row = next((s for s in out["stocks"] if s["symbol"] == sym), None)
    from app.search import universe
    e = next((x for x in universe() if x.symbol == sym), None)
    tags = eng.stock_tags(sym, e.sector if e else "")
    cfg = eng.load_config()
    return clean({"symbol": sym, "row": row, "tags": [{"tag": t, "weight": w, "meaning": cfg.tags.get(t, t)} for t, w in sorted(tags.items(), key=lambda x: -abs(x[1]))]})
