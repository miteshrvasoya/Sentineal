"""IPO module: keeping the IPO table up to date, linking each IPO to its stock, and collecting GMP, news and posts."""
from __future__ import annotations

import csv
import json
import time
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import ROOT
from app.data import calendar as cal
from app.data.models import Ipo, IpoGmp, IpoNews, IpoPost, IpoSub
from app.data.prices import ensure_prices, load_prices
from app.ipo import news as nw
from app.ipo import parse as P
from app.ipo import sources as src

LISTED_AFTER_CLOSE_DAYS = 9          # a closed IPO with no listing date is assumed listed after this many days


def today_ist() -> date:
    return datetime.now(cal.IST).date()


def status_of(i: Ipo, today: date | None = None) -> str:
    today = today or today_ist()
    d = lambda s: date.fromisoformat(s) if s else None  # noqa: E731
    o, c, l_ = d(i.open_date), d(i.close_date), d(i.listing_date)
    if l_ and l_ <= today:
        return "listed"
    if c and today > c:
        return "listed" if (today - c).days > LISTED_AFTER_CLOSE_DAYS and not l_ else "closed"
    if o and today < o:
        return "upcoming"
    if o and c and o <= today <= c:
        return "open"
    return "upcoming" if o is None and c is None else "open"


def upsert(db: Session, row: dict[str, Any], source: str) -> tuple[Ipo, bool]:
    key = P.norm_name(row["name"])
    if not key:
        raise ValueError("empty name")
    ipo = db.scalar(select(Ipo).where(Ipo.key == key))
    if ipo is None:
        ipo = next((i for i in db.scalars(select(Ipo)) if i.segment == row.get("segment", i.segment) and P.same_company(i.key, key)), None)
    created = ipo is None
    if created:
        ipo = Ipo(key=key, name=row["name"], segment=row.get("segment", "mainboard"), sources="[]")
        db.add(ipo)
    for f, col in (("open", "open_date"), ("close", "close_date"), ("listing_date", "listing_date"), ("price_lo", "price_lo"), ("price_hi", "price_hi"), ("lot", "lot_size")):
        v = row.get(f)
        if v is not None and getattr(ipo, col) is None:
            setattr(ipo, col, v)
    for f, col in (("size_cr", "size_cr"), ("sub_total", "sub_total"), ("listing_price", "listing_price_site")):
        if row.get(f) is not None:
            setattr(ipo, col, row[f])
    today = today_ist().isoformat()
    for cat, f in (("total", "sub_total"), ("retail", "sub_retail"), ("nii", "sub_nii"), ("qib", "sub_qib")):
        if row.get(f) is not None:
            add_sub(db, ipo, today, cat, float(row[f]), source)
    s = set(json.loads(ipo.sources or "[]"))
    s.add(source)
    ipo.sources = json.dumps(sorted(s))
    ipo.updated_at = int(time.time())
    db.flush()
    return ipo, created


async def sync_lists(db: Session, fetch: src.Fetcher = src.fetch_html, today: date | None = None) -> dict[str, Any]:
    got = await src.pull("list", fetch, today)
    new = 0
    for name, row in got["rows"]:
        try:
            _, c = upsert(db, row, name)
        except ValueError:
            continue
        new += int(c)
    db.commit()
    return {"rows": len(got["rows"]), "new": new, "report": got["report"]}


async def sync_gmp(db: Session, fetch: src.Fetcher = src.fetch_html, today: date | None = None) -> dict[str, Any]:
    got = await src.pull("gmp", fetch, today)
    day = (today or today_ist()).isoformat()
    n = created = 0
    for name, row in got["rows"]:
        try:
            ipo, c = upsert(db, row, name)
        except ValueError:
            continue
        created += int(c)
        n += int(add_gmp(db, ipo.id, day, row["gmp"], name, "site"))
    db.commit()
    return {"readings": n, "new_ipos": created, "report": got["report"]}


SUB_CATS = ("retail", "nii", "qib", "total")


def add_sub(db: Session, ipo: Ipo, day: str, category: str, times: float, source: str) -> None:
    """Record one subscription reading; the IPO's headline figures follow the newest day we hold."""
    if category not in SUB_CATS or times < 0 or times > 10_000:
        return
    db.flush()
    cur = db.scalar(select(IpoSub).where(IpoSub.ipo_id == ipo.id, IpoSub.day == day, IpoSub.category == category))
    if cur is None:
        db.add(IpoSub(ipo_id=ipo.id, day=day, category=category, times=times, ts=int(time.time()), source=source))
    else:
        cur.times, cur.ts, cur.source = times, int(time.time()), source
    db.flush()
    newest = db.scalar(select(func.max(IpoSub.day)).where(IpoSub.ipo_id == ipo.id, IpoSub.category == category))
    if newest is None or day >= newest:
        setattr(ipo, "sub_" + category, times)


def subscription(db: Session, ipo: Ipo) -> dict[str, Any]:
    """Day-wise subscription by category, plus a plain estimate of a retail applicant's chance of getting shares."""
    days: dict[str, dict[str, float]] = {}
    for r in db.scalars(select(IpoSub).where(IpoSub.ipo_id == ipo.id).order_by(IpoSub.day)):
        days.setdefault(r.day, {})[r.category] = r.times
    rows = [{"day": d, **{c: v.get(c) for c in SUB_CATS}} for d, v in sorted(days.items())]
    latest = {c: getattr(ipo, "sub_" + c) for c in SUB_CATS}
    rt = latest["retail"]
    chance = None
    if rt is not None and rt > 0:
        # shares are shared out roughly in proportion; above 1x a single application wins about 1 time in `rt` (a lottery once lots run out)
        chance = 1.0 if rt <= 1 else 1.0 / rt
    lot_cost = (ipo.price_hi or 0) * (ipo.lot_size or 0) or None
    return {"days": rows, "latest": latest, "retail_chance": chance, "lot_cost": lot_cost}


def add_gmp(db: Session, ipo_id: int, day: str, gmp: float, source: str, kind: str) -> bool:
    cur = db.scalar(select(IpoGmp).where(IpoGmp.ipo_id == ipo_id, IpoGmp.day == day, IpoGmp.source == source))
    if cur is None:
        db.add(IpoGmp(ipo_id=ipo_id, day=day, ts=int(time.time()), gmp=gmp, source=source, kind=kind))
        return True
    cur.gmp, cur.ts = gmp, int(time.time())
    return False


@lru_cache(maxsize=1)
def _nse_names() -> list[tuple[str, str]]:
    out = []
    try:
        with open(ROOT / "data" / "nse_equities.csv", newline="") as f:
            for r in csv.DictReader(f):
                out.append((P.norm_name(r["name"]), r["symbol"]))
    except OSError:
        pass
    return out


def resolve_symbol(name_key: str) -> str | None:
    names = _nse_names()
    for k, s in names:
        if k == name_key:
            return s
    best = [s for k, s in names if P.same_company(k, name_key)]
    return best[0] if len(best) == 1 else None


def link_symbols(db: Session) -> int:
    n = 0
    for i in db.scalars(select(Ipo).where(Ipo.symbol.is_(None))):
        if status_of(i) != "listed" or time.time() - i.symbol_checked < 7 * 86400:
            continue
        i.symbol_checked = int(time.time())
        i.symbol = resolve_symbol(i.key)
        n += int(bool(i.symbol))
    db.commit()
    return n


async def ensure_track(db: Session, router, ipo: Ipo) -> pd.DataFrame:  # type: ignore[no-untyped-def]
    """Daily prices from the listing date onwards (empty when the stock is not linked or prices are unavailable)."""
    if not ipo.symbol or not ipo.listing_date:
        return pd.DataFrame()
    start = pd.Timestamp(ipo.listing_date, tz="UTC") - pd.Timedelta(days=3)
    try:
        await ensure_prices(db, router, ipo.symbol, "1d", start=start, end=pd.Timestamp.now(tz="UTC"))
    except Exception:  # noqa: BLE001  (provider down: use what is stored)
        pass
    return track(db, ipo)


def track(db: Session, ipo: Ipo) -> pd.DataFrame:
    if not ipo.symbol or not ipo.listing_date:
        return pd.DataFrame()
    df = load_prices(db, ipo.symbol, "1d", int(pd.Timestamp(ipo.listing_date, tz="UTC").timestamp()) - 86400)
    if df.empty:
        return df
    days = pd.to_datetime(df.index, unit="s", utc=True).strftime("%Y-%m-%d")
    df = df.assign(day=days)
    return df[df["day"] >= ipo.listing_date].reset_index(drop=True)


async def fetch_news(db: Session, ipo: Ipo, get=None) -> int:  # type: ignore[no-untyped-def]
    return nw.store(db, ipo, await nw.fetch(ipo, today_ist(), get))


def gmp_series(db: Session, ipo_id: int, issue_price: float | None = None) -> dict[str, Any]:
    """Every GMP reading, by day. The combined line is the median of all readings that day (sites, stated in posts, manual)."""
    by: dict[str, dict[str, float]] = {}
    for g in db.scalars(select(IpoGmp).where(IpoGmp.ipo_id == ipo_id).order_by(IpoGmp.day)):
        by.setdefault(g.source, {})[g.day] = g.gmp
    tw: dict[str, list[float]] = {}
    for p in db.scalars(select(IpoPost).where(IpoPost.ipo_id == ipo_id, IpoPost.gmp.is_not(None))):
        d = datetime.fromtimestamp(p.posted_at, cal.IST).date().isoformat()
        tw.setdefault(d, []).append(p.gmp)  # type: ignore[arg-type]
    allv: dict[str, list[float]] = {}
    for vals in by.values():
        for d, v in vals.items():
            allv.setdefault(d, []).append(v)
    for d, vs in tw.items():
        allv.setdefault(d, []).extend(vs)
    median = lambda xs: float(pd.Series(xs).median())  # noqa: E731
    table = []
    srcs = sorted(by)
    prev = None
    for d in sorted(allv):
        vs = allv[d]
        m = median(vs)
        table.append({"day": d, "gmp": m, "lo": min(vs), "hi": max(vs), "n": len(vs), "change": None if prev is None else m - prev,
                      "implied": issue_price + m if issue_price else None, "pct": m / issue_price if issue_price else None,
                      "by_source": {k: by[k].get(d) for k in srcs}, "posts": float(pd.Series(tw[d]).median()) if d in tw else None})
        prev = m
    vals = [t["gmp"] for t in table]
    summary = None if not vals else {"first": vals[0], "last": vals[-1], "peak": max(vals), "low": min(vals), "days": len(vals),
                                     "trend": vals[-1] - vals[0], "disagreement": max((t["hi"] - t["lo"]) for t in table)}
    return {"table": table, "summary": summary, "source_names": srcs, "issue_price": issue_price, "sources": {k: [{"day": d, "gmp": v} for d, v in sorted(vals.items())] for k, vals in by.items()},
            "posts": [{"day": d, "gmp": median(v), "n": len(v)} for d, v in sorted(tw.items())],
            "combined": [{"day": d, "gmp": median(v)} for d, v in sorted(allv.items())]}


def daily_counts(db: Session, ipo_id: int) -> dict[str, dict[str, dict[str, float]]]:
    posts: dict[str, list[float]] = {}
    for t, s in db.query(IpoPost.posted_at, IpoPost.sentiment).filter(IpoPost.ipo_id == ipo_id):
        posts.setdefault(datetime.fromtimestamp(t, cal.IST).date().isoformat(), []).append(s)
    news: dict[str, list[float]] = {}
    for t, s in db.query(IpoNews.published_at, IpoNews.sentiment).filter(IpoNews.ipo_id == ipo_id):
        news.setdefault(datetime.fromtimestamp(t, cal.IST).date().isoformat(), []).append(s)
    f = lambda d: {k: {"n": len(v), "sentiment": sum(v) / len(v)} for k, v in d.items()}  # noqa: E731
    return {"posts": f(posts), "news": f(news)}


def next_x_target(db: Session, now: int | None = None) -> tuple[Ipo, str] | None:
    """Which IPO to search X for next, and the search text. Open/upcoming IPOs first (every 6 hours), then recent listings, then older history."""
    now = now or int(time.time())
    rows = [(status_of(i), i) for i in db.scalars(select(Ipo))]

    def need(i: Ipo, st: str) -> bool:
        age = now - i.x_searched_at
        if st in ("open", "upcoming", "closed"):
            return age > 6 * 3600
        return i.x_searched_at == 0

    cands = [(0 if st in ("open", "closed") else 1 if st == "upcoming" else 2, -(int(i.listing_date.replace("-", "")) if i.listing_date else 0), i) for st, i in rows if need(i, st)]
    if not cands:
        return None
    cands.sort(key=lambda x: (x[0], x[1]))
    i = cands[0][2]
    q = f'"{i.name.replace(" Limited", "").replace(" Ltd", "").strip()}" (IPO OR GMP OR subscription OR listing)'
    if status_of(i) == "listed" and i.open_date:
        a = date.fromisoformat(i.open_date) - timedelta(days=14)
        b = date.fromisoformat(i.listing_date or i.close_date or i.open_date) + timedelta(days=2)
        q += f" since:{a.isoformat()} until:{b.isoformat()}"
    return i, q


def search_url(q: str) -> str:
    import urllib.parse
    return "https://x.com/search?" + urllib.parse.urlencode({"q": q, "src": "typed_query", "f": "live"})
