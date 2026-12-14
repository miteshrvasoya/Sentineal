"""The Today screen and the setup check: what matters now, in plain words, and whether the app itself is healthy."""
from __future__ import annotations

import time
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import portfolio as pf
from app.config import get_settings
from app.data import calendar as cal
from app.data.models import Ipo, IpoGmp, MarketNews, Price, ProviderHealth

HOUR = 3600


def _ago(t: int | None) -> str:
    if not t:
        return "never"
    m = int((time.time() - t) / 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 60 else f"{m // 60} h ago" if m < 1440 else f"{m // 1440} days ago"


def prices_as_of(db: Session) -> str | None:
    """Date of the newest stored daily bar for the stocks that matter (watchlist and holdings)."""
    from app.data.analysis import close_series
    best: str | None = None
    for sym in pf.tracked_symbols(db)[:60]:
        c = close_series(db, sym, adjusted=False)
        if c is not None and len(c):
            d = str(c.index[-1].date())
            best = d if best is None or d > best else best
    return best


def freshness(db: Session, now: datetime | None = None) -> dict[str, Any]:
    from app.pulse import engine as eng
    now = now or datetime.now(cal.IST)
    asof = prices_as_of(db)
    want = cal.last_completed_session(now).isoformat()
    news = eng.last_fetch(db)
    ipo = db.scalar(select(func.max(Ipo.updated_at)))
    prices_stale = asof is None or asof < want
    news_stale = news is None or time.time() - news > 4 * HOUR
    return {"prices_as_of": asof, "prices_expected": want, "prices_stale": prices_stale, "news_at": news, "news_stale": news_stale, "news_ago": _ago(news),
            "ipo_at": ipo, "ipo_ago": _ago(ipo), "stale": prices_stale or news_stale}


def _upcoming_ipos(db: Session) -> list[dict[str, Any]]:
    from app.ipo import service as svc
    out = []
    for i in db.scalars(select(Ipo)):
        st = svc.status_of(i)
        if st not in ("open", "upcoming"):
            continue
        g = db.scalar(select(IpoGmp.gmp).where(IpoGmp.ipo_id == i.id).order_by(IpoGmp.day.desc(), IpoGmp.ts.desc()).limit(1))
        out.append({"id": i.id, "name": i.name, "status": st, "open_date": i.open_date, "close_date": i.close_date, "price_hi": i.price_hi, "gmp": g, "sub_total": i.sub_total})
    return sorted(out, key=lambda x: (x["status"] != "open", x["open_date"] or "9"))[:4]


def today(db: Session) -> dict[str, Any]:
    from app.api.routes_pulse import _mark
    from app.pulse import engine as eng
    summ = pf.summarize(db)
    fresh = freshness(db)
    s = summ["summary"]
    movers = sorted((r for r in summ["positions"] if r.get("day_change") is not None), key=lambda r: -abs(r["day_change"]))[:3]
    news = _mark(db, eng.impact(db, 3))["mine"][:4]
    owned_news = [n for n in news if n["owned"]]
    checks = [c for c in summ["checkup"] if c["level"] in ("high", "medium")][:3]
    ipos = _upcoming_ipos(db)
    setup = setup_check(db)
    steps: list[dict[str, str]] = []
    if summ["empty"]:
        steps.append({"level": "todo", "title": "Add what you own", "text": "Add your stocks (or connect Angel One) so this page can show your money, news and warnings.", "href": "/"})
    if setup["problems"]:
        steps.append({"level": "fix", "title": f"Fix {setup['problems']} thing{'s' if setup['problems'] > 1 else ''} in setup", "text": setup["first_problem"], "href": "/setup"})
    if fresh["stale"]:
        steps.append({"level": "info", "title": "Update the data", "text": "Prices or news are out of date. Press Update now (it also runs by itself when the scheduler is on).", "href": "/today"})
    for c in checks[:2]:
        steps.append({"level": "look", "title": c["title"], "text": c["text"], "href": "/"})
    if owned_news:
        steps.append({"level": "look", "title": f"News may affect {', '.join(n['symbol'] for n in owned_news[:3])}", "text": owned_news[0]["why"][0]["label"] + ": " + owned_news[0]["why"][0]["because"] + ".", "href": "/pulse"})
    opens = [i for i in ipos if i["status"] == "open"]
    if opens:
        steps.append({"level": "info", "title": f"{len(opens)} IPO{'s are' if len(opens) > 1 else ' is'} open for applications", "text": ", ".join(i["name"] for i in opens[:3]) + ". Read the subscription and GMP before deciding.", "href": "/ipo"})
    if not steps:
        steps.append({"level": "ok", "title": "Nothing needs your attention", "text": "No warnings, no stale data, no news touching your stocks. A quiet day is a fine day.", "href": "/"})
    if summ["empty"]:
        headline = "Welcome. Add your stocks to see how they are doing today."
    else:
        d = s["day_change"] or 0
        headline = f"Your investments are worth ₹{s['value']:,.0f}. Today {'up' if d >= 0 else 'down'} ₹{abs(d):,.0f}" + (f" ({s['day_change_pct'] * 100:+.1f}%)." if s.get("day_change_pct") is not None else ".")
    return {"headline": headline, "empty": summ["empty"], "summary": s, "movers": [{"symbol": r["symbol"], "name": r["name"], "day_change": r["day_change"], "day_change_pct": r.get("day_change_pct")} for r in movers],
            "news": news, "checkup": checks, "ipos": ipos, "steps": steps, "fresh": fresh, "setup": {"problems": setup["problems"], "ready": setup["ready"]},
            "market": cal.market_status()}


# ---------------------------------------------------------------- setup check

def _row(id_: str, title: str, status: str, message: str, fix: str = "", optional: bool = False) -> dict[str, Any]:
    return {"id": id_, "title": title, "status": status, "message": message, "fix": fix, "optional": optional}


def setup_check(db: Session) -> dict[str, Any]:
    s = get_settings()
    rows: list[dict[str, Any]] = []
    try:
        db.execute(select(1))
        rows.append(_row("db", "Database", "ok", "Your data is stored and readable."))
    except Exception as e:  # noqa: BLE001
        rows.append(_row("db", "Database", "fail", f"Cannot read the database ({str(e)[:80]}).", "Stop the app, check DATABASE_URL in .env, and start again with make dev."))
    n_bars = db.scalar(select(func.count()).select_from(Price)) or 0
    asof = prices_as_of(db)
    if not n_bars or not asof:
        rows.append(_row("prices", "Prices", "fail", "No prices are stored yet.", "Press Update now on the Today page, or run make seed."))
    else:
        want = cal.last_completed_session().isoformat()
        rows.append(_row("prices", "Prices", "ok" if asof >= want else "warn", f"Newest prices are from {asof}." + ("" if asof >= want else f" The latest finished session was {want}."), "" if asof >= want else "Press Update now on the Today page."))
    h = {x.name: x for x in db.scalars(select(ProviderHealth))}
    y = h.get("yahoo")
    if y is None or not y.last_success:
        rows.append(_row("yahoo", "Price source (Yahoo Finance)", "warn", "No successful price fetch yet." + (f" Last error: {y.last_error_msg[:80]}" if y and y.last_error_msg else ""),
                         "Check your internet connection and press Update now. Yahoo's free feed can also be down for a while."))
    else:
        recent_err = bool(y.last_error and y.last_error > y.last_success)
        rows.append(_row("yahoo", "Price source (Yahoo Finance)", "warn" if recent_err else "ok", f"Last successful fetch {_ago(y.last_success)}." + (" The most recent attempt failed." if recent_err else ""), "Try Update now again in a few minutes." if recent_err else ""))
    from app.pulse import engine as eng
    nf = eng.last_fetch(db)
    n_news = db.scalar(select(func.count()).select_from(MarketNews)) or 0
    rows.append(_row("news", "Market news", "ok" if nf and time.time() - nf < 6 * HOUR else "warn", f"{n_news} headlines stored; last read {_ago(nf)}." if nf else "No market news read yet.",
                     "" if nf and time.time() - nf < 6 * HOUR else "Press Update now, or open News & markets and press Read the latest news."))
    rows.append(_row("scheduler", "Automatic refresh", "ok" if s.scheduler_enabled else "warn", "On: prices, news, IPOs and holdings refresh by themselves while the app is running." if s.scheduler_enabled else "Off: nothing updates unless you press a button.",
                     "" if s.scheduler_enabled else "Put SCHEDULER_ENABLED=true in the .env file and restart."))
    year = date.today().year
    rows.append(_row("calendar", "Market holidays", "ok" if cal.holidays_known(year) else "warn", f"Holiday list covers {year}." if cal.holidays_known(year) else f"The holiday list does not cover {year}, so some 'is the market open' answers may be wrong.",
                     "" if cal.holidays_known(year) else "Update the holiday table in app/data/calendar.py (once a year)."))
    ipos = db.scalar(select(func.count()).select_from(Ipo)) or 0
    rows.append(_row("ipo", "IPO data", "ok" if ipos else "warn", f"{ipos} IPOs stored." if ipos else "No IPOs stored yet.", "" if ipos else "Open IPOs, then Data, then Update IPOs and GMP (make ipo-check tests the websites).", optional=True))
    llm = bool(s.openrouter_api_key or s.gemini_api_key or s.groq_api_key or s.openai_api_key or s.anthropic_api_key or s.ollama_base_url)
    rows.append(_row("ai", "AI explanations", "ok" if llm else "warn", "An AI provider is configured." if llm else "No AI key set. Everything else works; plain-English AI summaries are skipped.",
                     "" if llm else "Optional and free: make a key at openrouter.ai/keys, put OPENROUTER_API_KEY=... in .env, restart.", optional=True))
    angel = bool(s.angel_api_key and s.angel_client_code and s.angel_pin and s.angel_totp_secret)
    rows.append(_row("angel", "Angel One (holdings)", "ok" if angel else "warn", "Connected (read-only)." if angel else "Not connected. Add your stocks by hand, or connect Angel One to import them.", "" if angel else "Optional: see the Angel One card on My investments.", optional=True))
    from app.swing import collector as col
    seen = col.load_state().get("browser_seen")
    rows.append(_row("extension", "Chrome extension (X posts)", "ok" if seen and time.time() - seen < 1800 else "warn", f"The extension checked in {_ago(seen)}." if seen else "The extension has not checked in.",
                     "" if seen and time.time() - seen < 1800 else "Optional: install it from the extension folder and tick Browser sync (see Swing calls).", optional=True))
    bad = [r for r in rows if r["status"] != "ok" and not r["optional"]]
    return {"checks": rows, "problems": len(bad), "ready": not any(r["status"] == "fail" for r in rows), "first_problem": (bad[0]["message"] + " " + bad[0]["fix"]).strip() if bad else "",
            "optional_missing": sum(1 for r in rows if r["status"] != "ok" and r["optional"])}


# ---------------------------------------------------------------- refresh everything

async def refresh_all(db: Session, progress=None) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """Prices for your stocks, market news and IPO data, one after another. Each part may fail without stopping the others."""
    from app.data.ingest import backfill_many
    from app.deps import get_router
    from app.ipo import service as isvc
    from app.pulse import engine as eng
    out: dict[str, Any] = {}

    def p(x: float, m: str) -> None:
        if progress:
            progress(x, m)
    p(0.05, "Updating prices for your stocks")
    try:
        syms = list(dict.fromkeys(pf.tracked_symbols(db) + ["NIFTY 50", "INDIA VIX"]))
        res = await backfill_many(db, get_router(), syms, "1d")
        out["prices"] = {"ok": sum(bool(r["ok"]) for r in res), "failed": [r["symbol"] for r in res if not r["ok"]][:10]}
        from app.screener import engine as scr
        scr._cache.clear()
    except Exception as e:  # noqa: BLE001
        out["prices"] = {"error": str(e)[:120]}
    p(0.45, "Reading market news")
    try:
        out["news"] = await eng.refresh(db, 3, progress=lambda f, m: p(0.45 + 0.4 * f, m))
    except Exception as e:  # noqa: BLE001
        out["news"] = {"error": str(e)[:120]}
    p(0.9, "Updating IPO calendar and GMP")
    try:
        out["ipo"] = {"lists": (await isvc.sync_lists(db))["rows"], "gmp": (await isvc.sync_gmp(db))["readings"]}
    except Exception as e:  # noqa: BLE001
        out["ipo"] = {"error": str(e)[:120]}
    out["at"] = int(time.time())
    return out
