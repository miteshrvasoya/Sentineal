"""Headline -> themes ("drivers") -> companies.

The map from themes to companies is a hand-written rule of thumb in `config/impact.yaml` (sector defaults plus per-company overrides).
It is a transparent way to ask "who is exposed to this?", NOT a measured price relationship. Every score shows its reasons.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET  # noqa: S405  (fixed trusted host)
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import httpx
import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ROOT
from app.data.models import MarketNews
from app.providers.news_util import parse_ts, strip_html

URL = "https://news.google.com/rss/search"
HALF_LIFE_H = 36.0                     # a headline counts half as much after a day and a half
BROAD_QUERIES = ["Sensex Nifty market outlook", "Indian economy news", "global markets India impact"]
MIN_REFRESH_S = 20 * 60


@dataclass
class Driver:
    id: str
    label: str
    kind: str
    query: str
    match: list[re.Pattern]
    up: list[re.Pattern]
    down: list[re.Pattern]
    effects: dict[str, float]
    why: str


@dataclass
class Config:
    tags: dict[str, str]
    drivers: dict[str, Driver]
    sectors: dict[str, dict[str, float]]
    stocks: dict[str, dict[str, float]]


def _rx(words: list[str], raw: bool = False) -> list[re.Pattern]:
    return [re.compile(w if raw else rf"\b{re.escape(w)}\b", re.I) for w in words]


@lru_cache
def load_config(path: str | None = None) -> Config:
    d = yaml.safe_load(open(path or ROOT / "config" / "impact.yaml", encoding="utf-8"))
    drivers = {x["id"]: Driver(x["id"], x["label"], x["kind"], x["query"], _rx(x["match"], True), _rx(x.get("up", [])), _rx(x.get("down", [])),
                               {k: float(v) for k, v in x["effects"].items()}, x.get("why", "")) for x in d["drivers"]}
    return Config(d["tags"], drivers, {k: {t: float(w) for t, w in v.items()} for k, v in d["sectors"].items()},
                  {k.upper(): {t: float(w) for t, w in v.items()} for k, v in d["stocks"].items()})


def classify(title: str, sentiment: float, cfg: Config | None = None) -> list[dict[str, Any]]:
    """Which themes a headline is about and the direction (+1 / -1) of each. A headline can touch several."""
    cfg = cfg or load_config()
    out = []
    for dr in cfg.drivers.values():
        if not any(m.search(title) for m in dr.match):
            continue
        if dr.kind == "variable":
            up, down = any(r.search(title) for r in dr.up), any(r.search(title) for r in dr.down)
            if up == down:
                continue                                    # unclear whether it rose or fell: say nothing
            out.append({"id": dr.id, "dir": 1 if up else -1, "strength": 0.6})
        else:
            if abs(sentiment) < 0.05:
                continue
            out.append({"id": dr.id, "dir": 1 if sentiment > 0 else -1, "strength": round(min(1.0, max(0.3, abs(sentiment))), 2)})
    return out


def stock_tags(symbol: str, sector: str, cfg: Config | None = None) -> dict[str, float]:
    cfg = cfg or load_config()
    t = dict(cfg.sectors.get(sector, {}))
    t.update(cfg.stocks.get(symbol.upper(), {}))
    return {k: v for k, v in t.items() if abs(v) > 1e-9}


def decay(age_s: float) -> float:
    return 0.5 ** (max(0.0, age_s) / 3600.0 / HALF_LIFE_H)


def candidates(cfg: Config | None = None) -> list[tuple[str, str, str]]:
    """(symbol, name, sector) for every company the map knows about."""
    from app.search import universe
    cfg = cfg or load_config()
    return [(e.symbol, e.name, e.sector) for e in universe() if e.sector in cfg.sectors or e.symbol in cfg.stocks]


def impact(db: Session, days: int = 3, now: int | None = None, cfg: Config | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    now = now or int(time.time())
    rows = list(db.scalars(select(MarketNews).where(MarketNews.published_at >= now - days * 86400).order_by(MarketNews.published_at.desc())))
    drv: dict[str, dict[str, Any]] = {}
    arts = []
    for a in rows:
        hits = json.loads(a.hits or "[]")
        w = decay(now - a.published_at)
        arts.append({"title": a.title, "url": a.url, "source": a.source, "published_at": a.published_at, "sentiment": a.sentiment,
                     "drivers": [{"id": h["id"], "label": cfg.drivers[h["id"]].label, "dir": h["dir"]} for h in hits if h["id"] in cfg.drivers]})
        for h in hits:
            if h["id"] not in cfg.drivers:
                continue
            d = drv.setdefault(h["id"], {"id": h["id"], "label": cfg.drivers[h["id"]].label, "kind": cfg.drivers[h["id"]].kind, "why": cfg.drivers[h["id"]].why, "n": 0, "net": 0.0, "up": 0, "down": 0, "headlines": []})
            d["n"] += 1
            d["net"] += h["dir"] * h["strength"] * w
            d["up" if h["dir"] > 0 else "down"] += 1
            if len(d["headlines"]) < 4:
                d["headlines"].append({"title": a.title, "url": a.url, "source": a.source, "dir": h["dir"], "published_at": a.published_at})
    for d in drv.values():
        d["net"] = round(d["net"], 3)
        k = "variable" == d["kind"]
        n = d["net"]
        d["read"] = ("rising" if n > 0 else "falling" if n < 0 else "mixed") if k else ("good news" if n > 0.15 else "bad news" if n < -0.15 else "mixed news")
    stocks = []
    for sym, name, sector in candidates(cfg):
        tags = stock_tags(sym, sector, cfg)
        raw, why = 0.0, []
        for did, d in drv.items():
            dr = cfg.drivers[did]
            e = sum(dr.effects.get(t, 0.0) * w for t, w in tags.items())
            if abs(e) < 0.05 or abs(d["net"]) < 0.02:
                continue
            c = e * d["net"]
            raw += c
            top = [t for t in sorted(tags, key=lambda t: -abs(dr.effects.get(t, 0) * tags[t])) if dr.effects.get(t)][:2]
            why.append({"driver": did, "label": dr.label, "contribution": round(c, 3), "read": d["read"],
                        "because": "; ".join(f"it {cfg.tags[t]}" for t in top), "rule": dr.why, "headline": d["headlines"][0] if d["headlines"] else None})
        if not why:
            continue
        why.sort(key=lambda x: -abs(x["contribution"]))
        score = math.tanh(raw / 1.5)
        stocks.append({"symbol": sym, "name": name, "sector": sector, "score": round(score, 3), "raw": round(raw, 3), "why": why[:4],
                       "label": "may benefit" if score > 0.12 else "may be hurt" if score < -0.12 else "slight"})
    stocks.sort(key=lambda s: -s["score"])
    return {"days": days, "n_articles": len(rows), "drivers": sorted(drv.values(), key=lambda d: -abs(d["net"])), "stocks": stocks, "articles": arts[:60],
            "note": "A rule-of-thumb map of who is exposed to which kind of news, not a forecast. News can already be in the price."}


# ---------------------------------------------------------------- fetching

Getter = Callable[[str], Awaitable[bytes]]


def query_url(q: str, days: int) -> str:
    return f"{URL}?{urllib.parse.urlencode({'q': f'{q} when:{days}d', 'hl': 'en-IN', 'gl': 'IN', 'ceid': 'IN:en'})}"


def parse(xml: bytes) -> list[dict[str, Any]]:
    try:
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        return []
    out = []
    for it in root.iter("item"):
        title, link, pub = it.findtext("title"), it.findtext("link"), it.findtext("pubDate")
        if not (title and link and pub):
            continue
        src = it.findtext("source") or ""
        if src and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3]
        try:
            ts = parse_ts(pub)
        except Exception:  # noqa: BLE001
            continue
        out.append({"title": strip_html(title), "url": link, "source": src, "published_at": ts})
    return out


async def _http_get(url: str) -> bytes:
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.content


def store(db: Session, items: list[dict[str, Any]], cfg: Config | None = None, now: int | None = None) -> dict[str, int]:
    from app.ipo.posts import sentiment_of
    cfg = cfg or load_config()
    now = now or int(time.time())
    seen = {h for h, in db.query(MarketNews.url_hash)}
    fresh = []
    for it in items:
        h = hashlib.sha1(it["url"].encode()).hexdigest()[:16]
        if h not in seen:
            seen.add(h)
            fresh.append((h, it))
    sents = sentiment_of([it["title"] for _, it in fresh])
    kept = 0
    for (h, it), s in zip(fresh, sents, strict=True):
        hits = classify(it["title"], s, cfg)
        db.add(MarketNews(url_hash=h, title=it["title"][:400], url=it["url"][:500], source=it["source"][:60], published_at=it["published_at"], fetched_at=now, sentiment=s, hits=json.dumps(hits)))
        kept += bool(hits)
    db.commit()
    return {"new": len(fresh), "with_themes": kept}


async def refresh(db: Session, days: int = 3, get: Getter | None = None, progress: Callable[..., None] | None = None, pause: float = 0.6) -> dict[str, Any]:
    """Search Google News (keyless RSS) for each theme and a few broad market queries, store and classify what is new."""
    import asyncio
    cfg = load_config()
    get = get or _http_get
    qs = [d.query for d in cfg.drivers.values()] + BROAD_QUERIES
    new = themed = errors = 0
    for i, q in enumerate(qs):
        if progress:
            progress(i / len(qs), f"Reading news about: {q}")
        try:
            r = store(db, parse(await get(query_url(q, days))), cfg)
            new += r["new"]
            themed += r["with_themes"]
        except Exception:  # noqa: BLE001  one query failing must not stop the rest
            errors += 1
        if pause:
            await asyncio.sleep(pause)
    return {"queries": len(qs), "new": new, "with_themes": themed, "errors": errors, "at": int(time.time())}


def last_fetch(db: Session) -> int | None:
    from sqlalchemy import func
    return db.scalar(select(func.max(MarketNews.fetched_at)))
