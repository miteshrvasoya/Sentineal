"""IPO websites: where the IPO list, subscription figures and the grey-market premium (GMP) come from.

Sources are listed in config/ipo_sources.yaml so a changed web address can be fixed without touching code. Every source is optional: a source
that fails or changes layout is reported (`make ipo-check`) and skipped, never guessed at. Nothing here logs in or gets around anything:
pages are fetched like a browser would fetch them, politely, and cached.
"""
from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Any

import httpx
import yaml

from app.config import ROOT
from app.ipo import parse as P

CONFIG = ROOT / "config" / "ipo_sources.yaml"
UA = "Mozilla/5.0 (compatible; QuantLens personal research; +local)"
Fetcher = Callable[[str, bool], Awaitable[str]]
_cache: dict[str, tuple[float, str]] = {}
TTL = 600.0

LIST_SPEC = {
    "name": r"issuer|company|ipo name|^name|^ipo$",
    "open": r"open",
    "close": r"clos",
    "listing_date": r"listing date|list(ing)? on|^listing$",
    "price": r"issue price|price band|^price|offer price",
    "size": r"issue size|issue amount|total issue|^size|amount",
    "lot": r"\blot\b|market lot",
    "listing_price": r"listing at|listing price|list price|listed at",
    "sub": r"subscri|times",
    "sub_retail": r"retail|rii",
    "sub_nii": r"\bnii\b|\bhni\b|non.?institutional",
    "sub_qib": r"\bqib\b|qualified",
}
GMP_SPEC = {
    "name": r"ipo name|issuer|company|^name|^ipo$|ipo$",
    "gmp": r"^gmp|gmp\b|premium|grey|gray",
    "price": r"price|band",
    "open": r"open",
    "close": r"clos",
    "listing_date": r"listing|list date",
}


def load_config() -> list[dict[str, Any]]:
    try:
        return list(yaml.safe_load(CONFIG.read_text()).get("sources", []))
    except (OSError, ValueError, AttributeError):
        return []


def expand(url: str, today: date | None = None, years: int = 3) -> list[str]:
    """`{year}` in a web address is replaced by this year and the previous ones (history for the last years)."""
    if "{year}" not in url:
        return [url]
    y = (today or date.today()).year
    return [url.replace("{year}", str(y - k)) for k in range(years)]


async def browser_html(url: str) -> str:
    """Public page rendered in a real (not logged-in) browser: for sites that fill their tables with JavaScript."""
    import json

    from app.swing import collector as col
    out, _ = await col.run_process(["node", str(col.TOOL / "collector.cjs"), "page", "--url", url])
    d = json.loads(out.decode().splitlines()[-1])
    if not d.get("ok"):
        raise RuntimeError(d.get("error") or "browser render failed")
    return str(d.get("html", ""))


async def fetch_html(url: str, render: bool = False) -> str:
    hit = _cache.get(url)
    if hit and time.monotonic() - hit[0] < TTL:
        return hit[1]
    if render:
        html = await browser_html(url)
    else:
        async with httpx.AsyncClient(timeout=25, follow_redirects=True, headers={"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"}) as c:
            r = await c.get(url)
            r.raise_for_status()
            html = r.text
    _cache[url] = (time.monotonic(), html)
    return html


def list_rows(html: str, today: date | None = None) -> list[dict[str, Any]]:
    """IPO list pages -> normalised rows."""
    yr = (today or date.today()).year
    out = []
    for r in P.best_rows(html, LIST_SPEC):
        name = r["name"]
        lo, hi = P.price_band(r.get("price"))
        opn = P.parse_date(r.get("open"), yr)
        row = {"name": re.sub(r"\s+", " ", name).strip(), "open": opn, "close": P.parse_date(r.get("close"), int(opn[:4]) if opn else yr),
               "listing_date": P.parse_date(r.get("listing_date"), int(opn[:4]) if opn else yr), "price_lo": lo, "price_hi": hi,
               "size_cr": P.num(r.get("size")), "lot": int(P.num(r.get("lot")) or 0) or None, "listing_price": P.num(r.get("listing_price")),
               "sub_total": P.num(r.get("sub")), "sub_retail": P.num(r.get("sub_retail")), "sub_nii": P.num(r.get("sub_nii")), "sub_qib": P.num(r.get("sub_qib")), "segment": P.segment_of(name)}
        if row["open"] or row["listing_date"] or row["price_hi"]:
            out.append(row)
    return out


def gmp_rows(html: str, today: date | None = None) -> list[dict[str, Any]]:
    yr = (today or date.today()).year
    out = []
    for r in P.best_rows(html, GMP_SPEC):
        g = r.get("gmp", "")
        if not g or not re.search(r"\d", g):
            continue
        lo, hi = P.price_band(r.get("price"))
        opn = P.parse_date(r.get("open"), yr)
        out.append({"name": re.sub(r"\s+", " ", r["name"]).strip(), "gmp": P.num(g), "price_lo": lo, "price_hi": hi, "open": opn,
                    "close": P.parse_date(r.get("close"), int(opn[:4]) if opn else yr), "listing_date": P.parse_date(r.get("listing_date"), int(opn[:4]) if opn else yr),
                    "segment": P.segment_of(r["name"])})
    return [x for x in out if x["gmp"] is not None]


async def pull(kind: str, fetch: Fetcher = fetch_html, today: date | None = None, only: str | None = None) -> dict[str, Any]:
    """Fetch every configured source of this kind. Returns {rows: [(source, row)], report: [per-source outcome]}."""
    rows: list[tuple[str, dict[str, Any]]] = []
    report: list[dict[str, Any]] = []
    for src in load_config():
        if src.get("kind") != kind or (only and src.get("name") != only):
            continue
        for url in expand(src["url"], today):
            rep: dict[str, Any] = {"source": src["name"], "url": url, "ok": False, "rows": 0}
            try:
                try:
                    html = await fetch(url, bool(src.get("render")))
                    got = (list_rows if kind == "list" else gmp_rows)(html, today)
                    if not got and not src.get("render") and src.get("render_fallback", True):
                        html = await fetch(url, True)
                        got = (list_rows if kind == "list" else gmp_rows)(html, today)
                        rep["rendered"] = True
                except Exception as e:  # noqa: BLE001
                    raise RuntimeError(str(e)[:160]) from None
                rep.update(ok=bool(got), rows=len(got))
                if not got:
                    rep["error"] = "page loaded but no table with the expected columns was found (layout may have changed)"
                rows += [(src["name"], g) for g in got]
            except RuntimeError as e:
                rep["error"] = str(e)
            report.append(rep)
            await asyncio.sleep(0)
    return {"rows": rows, "report": report}
