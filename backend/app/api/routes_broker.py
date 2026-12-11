"""Angel One connection: status, read-only holdings sync, and saving imported holdings into your own records."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import broker
from app import portfolio as pf
from app.api.routes_fund import get_fund_provider, load_fundamentals
from app.data.db import get_session
from app.data.models import Member
from app.deps import get_angel, get_router

router = APIRouter()


async def refresh_holding_data(db: Session, symbols: list[str], r, fprov) -> dict:  # type: ignore[no-untyped-def]
    """Fetch prices (and company financials) for stocks you own so every screen and calculation includes them."""
    from app.data.ingest import backfill_many
    from app.screener import engine as scr
    prices = await backfill_many(db, r, symbols, "1d")
    funds_failed = []
    for s in symbols:
        try:
            await load_fundamentals(db, fprov, s)
        except Exception:  # noqa: BLE001  financials are a bonus
            funds_failed.append(s)
    scr._cache.clear()
    return {"price_problems": [x["symbol"] for x in prices if not x.get("ok")], "financials_missing": funds_failed}


@router.get("/broker/angelone/status")
def get_status(member: int = 1, db: Session = Depends(get_session), angel=Depends(get_angel)) -> dict:  # type: ignore[no-untyped-def]
    from app import members as mb
    m = _member(db, member)
    out = broker.status(db, mb.angel_for(m, angel), m.id)
    out["member"] = {"id": m.id, "name": m.name, "env_key": m.env_key}
    if m.env_key:
        out["steps"] = [x.replace("ANGEL_API_KEY", f"ANGEL_{m.env_key}_API_KEY").replace("ANGEL_CLIENT_CODE", f"ANGEL_{m.env_key}_CLIENT_CODE")
                        .replace("ANGEL_PIN", f"ANGEL_{m.env_key}_PIN").replace("ANGEL_TOTP_SECRET", f"ANGEL_{m.env_key}_TOTP_SECRET") for x in out["steps"]]
        out["missing"] = [x.replace("ANGEL_", f"ANGEL_{m.env_key}_", 1) for x in out["missing"]]
    return out


def _member(db: Session, member: int):  # type: ignore[no-untyped-def]
    from app import members as mb
    mb.ensure_default(db)
    m = db.get(Member, member)
    if m is None:
        raise HTTPException(404, "no such family member")
    return m


@router.post("/broker/angelone/sync")
async def sync(member: int | None = None, db: Session = Depends(get_session), angel0=Depends(get_angel), r=Depends(get_router), fprov=Depends(get_fund_provider)) -> dict:  # type: ignore[no-untyped-def]
    """Read-only holdings sync for one member, or (no member) for everyone who has Angel One keys in .env."""
    from app import members as mb
    from app.data import jobs
    from app.deps import _session_ctx
    ms = [_member(db, member)] if member is not None else mb.all_members(db)
    async with jobs.tracked(_session_ctx, "broker_sync") as progress:
        results: dict[str, Any] = {}
        for k, m in enumerate(ms):
            angel = mb.angel_for(m, angel0)
            if member is None and not angel.is_configured():
                continue
            progress(0.1 + 0.6 * k / len(ms), f"Reading {m.name}'s holdings from Angel One")
            results[m.name] = {"member": m.id, **await broker.sync(db, angel, m.id)}
        if any(x.get("ok") for x in results.values()):
            progress(0.75, "Refreshing prices and company numbers for the stocks everyone owns")
            data = await refresh_holding_data(db, pf.holding_symbols(db), r, fprov)
            for x in results.values():
                if x.get("ok"):
                    x["data"] = data
    if len(results) == 1:
        return next(iter(results.values()))
    if not results:
        return {"ok": False, "configured": False, "message": "Nobody has Angel One keys in .env yet.", "members": {}}
    return {"ok": all(x.get("ok") for x in results.values()), "configured": True, "members": results,
            "count": sum(x.get("count", 0) for x in results.values()), "message": "; ".join(f"{k}: {'ok' if v.get('ok') else v.get('message', 'failed')}" for k, v in results.items())}


class Adopt(BaseModel):
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    member: int | None = None


@router.post("/broker/angelone/adopt")
def adopt(body: Adopt, db: Session = Depends(get_session)) -> dict:
    """Add the broker-only holdings to your own records as purchases dated `date` (the broker feed has no purchase dates)."""
    if body.date > datetime.now().date().isoformat():
        raise HTTPException(422, "the date is in the future")
    try:
        n = pf.adopt_broker(db, body.date, body.member)
    except pf.PortfolioError as e:
        raise HTTPException(422, str(e)) from e
    return {"added": n}
