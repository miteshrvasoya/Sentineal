"""Google News (keyless RSS) for one IPO, around its announcement and listing."""
from __future__ import annotations

import hashlib
import time
import urllib.parse
import xml.etree.ElementTree as ET  # noqa: S405  (a fixed trusted host; no local entity expansion)
from datetime import date, timedelta

import httpx
from sqlalchemy.orm import Session

from app.data.models import Ipo, IpoNews
from app.ipo import posts as po
from app.providers.news_util import parse_ts, strip_html

URL = "https://news.google.com/rss/search"


def window(ipo: Ipo, today: date | None = None) -> tuple[date, date]:
    today = today or date.today()
    anchor = date.fromisoformat(ipo.open_date or ipo.close_date or ipo.listing_date or today.isoformat())
    end = date.fromisoformat(ipo.listing_date) + timedelta(days=3) if ipo.listing_date else anchor + timedelta(days=25)
    return anchor - timedelta(days=30), min(end, today + timedelta(days=1))


def query_url(ipo: Ipo, a: date, b: date) -> str:
    q = f'"{ipo.name}" IPO after:{a.isoformat()} before:{b.isoformat()}'
    return f"{URL}?{urllib.parse.urlencode({'q': q, 'hl': 'en-IN', 'gl': 'IN', 'ceid': 'IN:en'})}"


def parse(xml: bytes, key: str) -> list[dict]:
    try:
        root = ET.fromstring(xml)  # noqa: S314
    except ET.ParseError:
        return []
    out = []
    names = po.aliases(key)
    for it in root.iter("item"):
        title, link, pub = it.findtext("title"), it.findtext("link"), it.findtext("pubDate")
        if not (title and link and pub):
            continue
        src = it.findtext("source") or ""
        if src and title.endswith(f" - {src}"):
            title = title[: -len(src) - 3]
        text = po._flat(title + " " + strip_html(it.findtext("description") or ""))
        if not any(f" {a} " in text for a in names):          # Google matches loosely; keep only articles that name the company
            continue
        try:
            ts = parse_ts(pub)
        except Exception:  # noqa: BLE001
            continue
        out.append({"title": title.strip(), "url": link, "source": src, "published_at": ts})
    return out


async def fetch(ipo: Ipo, today: date | None = None, get=None) -> list[dict]:  # type: ignore[no-untyped-def]
    a, b = window(ipo, today)
    url = query_url(ipo, a, b)
    if get is not None:
        content = await get(url)
    else:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as c:
            r = await c.get(url)
            r.raise_for_status()
            content = r.content
    return parse(content, ipo.key)[:120]


def store(db: Session, ipo: Ipo, items: list[dict]) -> int:
    seen = {h for h, in db.query(IpoNews.url_hash).filter(IpoNews.ipo_id == ipo.id)}
    fresh = []
    for it in items:
        h = hashlib.sha1(it["url"].encode()).hexdigest()[:16]
        if h not in seen:
            seen.add(h)
            fresh.append((h, it))
    sents = po.sentiment_of([it["title"] for _, it in fresh])
    for (h, it), s in zip(fresh, sents, strict=True):
        db.add(IpoNews(ipo_id=ipo.id, url_hash=h, title=it["title"][:400], url=it["url"][:500], source=it["source"][:60], published_at=it["published_at"], sentiment=s))
    ipo.news_fetched_at = int(time.time())
    db.commit()
    return len(fresh)
