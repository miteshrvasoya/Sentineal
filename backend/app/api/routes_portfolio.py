"""My Investments: transactions, positions, profit and loss, history and check-up."""
from __future__ import annotations

import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import members as mb
from app import portfolio as pf
from app.api.routes_fund import clean
from app.data.db import get_session
from app.data.models import BrokerHolding, Member, PortfolioTxn
from app.deps import get_router

router = APIRouter()


class TxnIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    side: str = Field(pattern="^(buy|sell)$")
    qty: float = Field(gt=0, le=1e9)
    price: float = Field(gt=0, le=1e8)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    fees: float = Field(0.0, ge=0, le=1e8)
    note: str = Field("", max_length=300)
    member_id: int = Field(1, ge=1)


class Bulk(BaseModel):
    transactions: list[TxnIn] = Field(max_length=500)


def _row(t: PortfolioTxn) -> dict:
    return {"id": t.id, "symbol": t.symbol, "side": t.side, "qty": t.qty, "price": t.price, "fees": t.fees, "date": t.date, "note": t.note, "amount": t.qty * t.price, "member_id": t.member_id or 1}


def _to_orm(x: TxnIn) -> PortfolioTxn:
    return PortfolioTxn(symbol=x.symbol.upper().strip(), side=x.side, qty=x.qty, price=x.price, fees=x.fees, date=x.date, note=x.note.strip(), created=int(time.time()), member_id=x.member_id)


async def _fetch_prices(db: Session, symbols: list[str], r) -> list[dict]:  # type: ignore[no-untyped-def]
    from app.data.ingest import backfill_many
    try:
        return await backfill_many(db, r, symbols, "1d")
    except Exception as e:  # noqa: BLE001  saving the transaction must never fail because a price provider is down
        return [{"symbol": s, "ok": False, "error": str(e)[:100]} for s in symbols]


@router.get("/portfolio")
def get_portfolio(member: int | None = None, db: Session = Depends(get_session)) -> dict:
    """member omitted = everyone in the family added together."""
    try:
        return clean(pf.summarize(db, member))
    except KeyError:
        raise HTTPException(404, "no such family member") from None


@router.get("/portfolio/history")
def get_history(member: int | None = None, db: Session = Depends(get_session)) -> dict:
    try:
        return clean(pf.history(db, member=member))
    except KeyError:
        raise HTTPException(404, "no such family member") from None


@router.get("/portfolio/transactions")
def list_txns(member: int | None = None, db: Session = Depends(get_session)) -> list[dict]:
    names = mb.names(db)
    return [{**_row(t), "member": names.get(t.member_id or 1, "")} for t in sorted(db.scalars(select(PortfolioTxn)), key=lambda t: (t.date, t.id), reverse=True)
            if member is None or (t.member_id or 1) == member]


@router.post("/portfolio/transactions", status_code=201)
async def add_txn(body: Bulk | TxnIn, db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    items = body.transactions if isinstance(body, Bulk) else [body]
    known = set(mb.names(db))
    bad = sorted({x.member_id for x in items} - known)
    if bad:
        raise HTTPException(422, "Unknown family member. Add them first under 'Family'.")
    new = [_to_orm(x) for x in items]
    existing = list(db.scalars(select(PortfolioTxn)))
    try:
        pf.validate_new(existing, new)
    except pf.PortfolioError as e:
        raise HTTPException(422, str(e)) from e
    db.add_all(new)
    db.commit()
    syms = sorted({t.symbol for t in new})
    fetched = await _fetch_prices(db, syms, r)
    missing = [f["symbol"] for f in fetched if not f.get("ok")]
    return {"added": len(new), "ids": [t.id for t in new], "price_problems": missing,
            "message": "Saved." + (f" Could not fetch prices for {', '.join(missing)} yet (check the symbol or your internet connection); use Refresh prices later." if missing else "")}


@router.delete("/portfolio/transactions/{txn_id}")
def delete_txn(txn_id: int, db: Session = Depends(get_session)) -> dict:
    t = db.get(PortfolioTxn, txn_id)
    if t is None:
        raise HTTPException(404, "no such transaction")
    rest = [x for x in db.scalars(select(PortfolioTxn)) if x.id != txn_id]
    try:
        pf.replay(rest)
    except pf.PortfolioError as e:
        raise HTTPException(409, f"Deleting this would make a later sale impossible. {e}") from e
    db.delete(t)
    db.commit()
    return {"deleted": txn_id}


@router.post("/portfolio/refresh")
async def refresh(db: Session = Depends(get_session), r=Depends(get_router)) -> dict:  # type: ignore[no-untyped-def]
    syms = sorted({t.symbol for t in db.scalars(select(PortfolioTxn))})
    if not syms:
        return {"refreshed": 0, "problems": []}
    from app.data import jobs
    from app.deps import _session_ctx
    async with jobs.tracked(_session_ctx, "portfolio_refresh") as progress:
        progress(0.1, f"Fetching prices for {len(syms)} stocks")
        res = await _fetch_prices(db, syms, r)
    from app.screener import engine as scr
    scr._cache.clear()
    return {"refreshed": sum(bool(x.get("ok")) for x in res), "problems": [{"symbol": x["symbol"], "error": x.get("error", "")} for x in res if not x.get("ok")],
            "at": datetime.now().isoformat(timespec="seconds")}


# ---------------- family members ----------------

class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    env_key: str = Field("", max_length=20, description="Optional word for this person's Angel One keys in .env, e.g. DAD -> ANGEL_DAD_API_KEY")


@router.get("/members")
def list_members(db: Session = Depends(get_session)) -> list[dict]:
    return mb.view(db)


@router.post("/members", status_code=201)
def add_member(body: MemberIn, db: Session = Depends(get_session)) -> dict:
    name, key = mb.clean_name(body.name), mb.clean_key(body.env_key)
    if not name:
        raise HTTPException(422, "Give the person a name.")
    if name.lower() in {m.name.lower() for m in mb.all_members(db)}:
        raise HTTPException(409, f"{name} is already in the family list.")
    if key and key in {m.env_key for m in mb.all_members(db)}:
        raise HTTPException(409, "Another person already uses that key word.")
    m = Member(name=name, env_key=key, created=int(time.time()))
    db.add(m)
    db.commit()
    return {"id": m.id, "name": m.name, "env_key": m.env_key}


@router.patch("/members/{member_id}")
def edit_member(member_id: int, body: MemberIn, db: Session = Depends(get_session)) -> dict:
    m = db.get(Member, member_id)
    if m is None:
        raise HTTPException(404, "no such family member")
    name, key = mb.clean_name(body.name), mb.clean_key(body.env_key)
    if not name:
        raise HTTPException(422, "Give the person a name.")
    if any(o.id != m.id and o.name.lower() == name.lower() for o in mb.all_members(db)):
        raise HTTPException(409, f"{name} is already in the family list.")
    if member_id != mb.DEFAULT_ID:
        if key and any(o.id != m.id and o.env_key == key for o in mb.all_members(db)):
            raise HTTPException(409, "Another person already uses that key word.")
        m.env_key = key
    m.name = name
    db.commit()
    return {"id": m.id, "name": m.name, "env_key": m.env_key}


@router.delete("/members/{member_id}")
def delete_member(member_id: int, confirm: bool = False, db: Session = Depends(get_session)) -> dict:
    """Remove a person and everything recorded for them (their trades and their Angel One snapshot). Needs ?confirm=true."""
    if member_id == mb.DEFAULT_ID:
        raise HTTPException(409, "The first person ('Me') cannot be removed. Rename them instead.")
    m = db.get(Member, member_id)
    if m is None:
        raise HTTPException(404, "no such family member")
    n = db.query(PortfolioTxn).filter(PortfolioTxn.member_id == member_id).count()
    if (n or db.query(BrokerHolding).filter(BrokerHolding.member_id == member_id).count()) and not confirm:
        raise HTTPException(409, f"{m.name} has {n} recorded trades. Send confirm=true to delete them together with the person.")
    db.query(PortfolioTxn).filter(PortfolioTxn.member_id == member_id).delete()
    db.query(BrokerHolding).filter(BrokerHolding.member_id == member_id).delete()
    db.delete(m)
    db.commit()
    return {"deleted": member_id, "trades_deleted": n}
