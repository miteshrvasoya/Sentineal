"""Family members: whose investments are being tracked. Id 1 is always "Me"; everyone else is added by name.

Each member can have their own Angel One login. The keys live only in `.env` (never in the database, never sent to the browser):
for a member whose key word is DAD the names are ANGEL_DAD_API_KEY, ANGEL_DAD_CLIENT_CODE, ANGEL_DAD_PIN and ANGEL_DAD_TOTP_SECRET.
Members without keys are still fully supported: add their trades by hand or by CSV.
"""
from __future__ import annotations

import os
import re
import time
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ROOT, get_settings
from app.data.models import BrokerHolding, Member, PortfolioTxn

DEFAULT_ID = 1
_NAME = re.compile(r"[^\w .'-]+")
_clients: dict[str, Any] = {}


def ensure_default(db: Session) -> None:
    if db.get(Member, DEFAULT_ID) is None:
        db.add(Member(id=DEFAULT_ID, name="Me", env_key="", created=int(time.time())))
        db.commit()


def all_members(db: Session) -> list[Member]:
    ensure_default(db)
    return list(db.scalars(select(Member).order_by(Member.id)))


def ids(db: Session, member: int | None) -> list[int]:
    """The members a screen is about: one, or everyone when `member` is None."""
    ms = all_members(db)
    if member is None:
        return [m.id for m in ms]
    if member not in {m.id for m in ms}:
        raise KeyError(member)
    return [member]


def names(db: Session) -> dict[int, str]:
    return {m.id: m.name for m in all_members(db)}


def clean_name(name: str) -> str:
    return _NAME.sub("", name).strip()[:40]


def clean_key(key: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", key.upper())[:20]


def env_creds(env_key: str) -> dict[str, str]:
    """The Angel One keys for one member, read from .env / the environment each time (so editing .env needs no code change)."""
    if not env_key:
        s = get_settings()
        return {"api_key": s.angel_api_key, "client": s.angel_client_code, "pin": s.angel_pin, "totp": s.angel_totp_secret}
    file = dotenv_values(ROOT / ".env")

    def get(suffix: str) -> str:
        name = f"ANGEL_{env_key}_{suffix}"
        return str(os.environ.get(name) or file.get(name) or "").strip()

    return {"api_key": get("API_KEY"), "client": get("CLIENT_CODE"), "pin": get("PIN"), "totp": get("TOTP_SECRET")}


def angel_for(member: Member, default=None):  # type: ignore[no-untyped-def]
    """The Angel One client for a member (the shared one for "Me", so prices and holdings share a login session)."""
    from app.deps import get_angel
    from app.providers.angelone import AngelOneProvider
    if not member.env_key:
        return default or get_angel()
    creds = env_creds(member.env_key)
    c = _clients.get(member.env_key)
    if c is None or c.creds != creds:
        c = _clients[member.env_key] = AngelOneProvider(creds=creds)
    return c


def view(db: Session) -> list[dict[str, Any]]:
    out = []
    for m in all_members(db):
        c = env_creds(m.env_key)
        out.append({"id": m.id, "name": m.name, "env_key": m.env_key, "angel_configured": all(c.values()),
                    "needs": [f"ANGEL_{m.env_key}_{x}" if m.env_key else f"ANGEL_{x}" for x in ("API_KEY", "CLIENT_CODE", "PIN", "TOTP_SECRET")] if m.env_key or not all(c.values()) else [],
                    "transactions": db.query(PortfolioTxn).filter(PortfolioTxn.member_id == m.id).count(),
                    "broker_holdings": db.query(BrokerHolding).filter(BrokerHolding.member_id == m.id).count()})
    return out
