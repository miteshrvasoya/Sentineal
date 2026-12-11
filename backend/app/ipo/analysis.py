"""IPO analysis: one row of facts per IPO, then cross-IPO statistics on how buzz, GMP and subscription relate to listing and later prices.

Honesty rules (all in the output, not just here):
  * the listing gain is measured against the ISSUE price at the LISTING-day open, the price a normal applicant could not improve on;
  * "after listing" returns start at that listing open too, so a high-buzz IPO is not credited for gains that happened before you could act;
  * with fewer than MIN_N IPOs a statistic is shown as 'too few to say' instead of a number;
  * correlation is not cause: a buzzing IPO is usually also a good business with a hot market behind it.
"""
from __future__ import annotations

import math
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data import calendar as cal
from app.data.models import Ipo, IpoNews, IpoPost
from app.ipo import service as svc

MIN_N = 12
AFTER = (5, 20, 60)


def issue_price(i: Ipo) -> float | None:
    return i.price_hi or i.price_lo


def pct(a: float | None, b: float | None) -> float | None:
    return None if a is None or not b else a / b - 1


def price_facts(i: Ipo, df: pd.DataFrame) -> dict[str, Any]:
    ip = issue_price(i)
    out: dict[str, Any] = {"listing_open": None, "listing_close": None, "listing_gain": None, "day1_gain": None, "now": None, "now_return": None, "now_vs_listing": None,
                           "peak_return": None, "trough_return": None, "sessions": 0, "listing_source": None, **{f"after_{k}": None for k in AFTER}}
    if not df.empty:
        lo = float(df["open"].iloc[0])
        out.update(listing_open=lo, listing_close=float(df["close"].iloc[0]), listing_source="price history", sessions=len(df), now=float(df["close"].iloc[-1]))
        out["listing_gain"] = pct(lo, ip)
        out["day1_gain"] = pct(out["listing_close"], ip)
        out["now_return"] = pct(out["now"], ip)
        out["now_vs_listing"] = pct(out["now"], lo)
        out["peak_return"] = pct(float(df["high"].max()), ip)
        out["trough_return"] = pct(float(df["low"].min()), ip)
        for k in AFTER:
            if len(df) > k:
                out[f"after_{k}"] = pct(float(df["close"].iloc[k]), lo)
    elif i.listing_price_site:
        out.update(listing_open=i.listing_price_site, listing_gain=pct(i.listing_price_site, ip), listing_source="website")
    return out


def buzz_window(i: Ipo, today: date | None = None) -> tuple[int, int]:
    """Epoch seconds from 3 weeks before the issue opens to the listing day (or now, for an IPO not yet listed)."""
    today = today or svc.today_ist()
    a = date.fromisoformat(i.open_date or i.close_date or i.listing_date or today.isoformat()) - timedelta(days=21)
    b = date.fromisoformat(i.listing_date) if i.listing_date else today
    ts = lambda d, end: int(datetime(d.year, d.month, d.day, 23 if end else 0, 59 if end else 0, tzinfo=cal.IST).timestamp())  # noqa: E731
    return ts(a, False), ts(min(b, today), True)


def buzz_facts(db: Session, i: Ipo, gm: dict[str, Any]) -> dict[str, Any]:
    a, b = buzz_window(i)
    news = [s for t, s in db.query(IpoNews.published_at, IpoNews.sentiment).filter(IpoNews.ipo_id == i.id) if a <= t <= b]
    posts = [(t, s, h) for t, s, h in db.query(IpoPost.posted_at, IpoPost.sentiment, IpoPost.handle).filter(IpoPost.ipo_id == i.id) if a <= t <= b]
    sub_ok = i.sub_total is not None
    comb = gm["combined"]
    pre = [c for c in comb if not i.listing_date or c["day"] < i.listing_date]
    ip = issue_price(i)
    final = pre[-1]["gmp"] if pre else None
    peak = max((c["gmp"] for c in pre), default=None)
    first = pre[0]["gmp"] if pre else None
    return {"news_n": len(news), "news_sentiment": float(np.mean(news)) if news else None,
            "posts_n": len(posts), "posts_authors": len({h for _, _, h in posts}), "posts_sentiment": float(np.mean([s for _, s, _ in posts])) if posts else None,
            "buzz": len(news) + len(posts), "has_buzz_data": bool(i.news_fetched_at or i.x_searched_at or posts),
            "gmp_final": final, "gmp_peak": peak, "gmp_first": first, "gmp_pct": (final / ip) if final is not None and ip else None,
            "gmp_readings": len(pre), "gmp_trend": (final - first) if final is not None and first is not None and len(pre) > 1 else None,
            "subscription": i.sub_total if sub_ok else None}


def row(db: Session, i: Ipo, df: pd.DataFrame) -> dict[str, Any]:
    gm = svc.gmp_series(db, i.id)
    r = {"id": i.id, "name": i.name, "segment": i.segment, "symbol": i.symbol, "status": svc.status_of(i), "open_date": i.open_date, "close_date": i.close_date,
         "listing_date": i.listing_date, "price_lo": i.price_lo, "price_hi": i.price_hi, "issue_price": issue_price(i), "size_cr": i.size_cr, "lot_size": i.lot_size,
         "sub_retail": i.sub_retail, "sub_nii": i.sub_nii, "sub_qib": i.sub_qib}
    r.update(price_facts(i, df))
    r.update(buzz_facts(db, i, gm))
    r["gmp_error"] = (r["listing_gain"] - r["gmp_pct"]) if r["listing_gain"] is not None and r["gmp_pct"] is not None else None
    r["gmp_estimated_listing"] = (issue_price(i) + r["gmp_final"]) if r["gmp_final"] is not None and issue_price(i) else None
    return r


def _clean(xs: Iterable[float | None]) -> list[float]:
    return [x for x in xs if x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))]


def spearman(rows: list[dict[str, Any]], x: str, y: str, transform=None, seed: int = 7) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    pairs = [(transform(r[x]) if transform else r[x], r[y]) for r in rows if r.get(x) is not None and r.get(y) is not None]
    pairs = [(a, b) for a, b in pairs if a is not None and not math.isnan(a)]
    n = len(pairs)
    out: dict[str, Any] = {"x": x, "y": y, "n": n, "rho": None, "p": None, "ci": None, "enough": n >= MIN_N}
    if n < 5 or len({a for a, _ in pairs}) < 3 or len({b for _, b in pairs}) < 3:
        return out
    a, b = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
    rho, p = sps.spearmanr(a, b)
    out.update(rho=float(rho), p=float(p))
    if n >= MIN_N:
        rng = np.random.default_rng(seed)
        bs = []
        for _ in range(1000):
            ix = rng.integers(0, n, n)
            if len(set(a[ix])) > 2 and len(set(b[ix])) > 2:
                bs.append(sps.spearmanr(a[ix], b[ix])[0])
        if len(bs) > 200:
            out["ci"] = [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))]
    return out


def terciles(rows: list[dict[str, Any]], by: str, ys: tuple[str, ...]) -> list[dict[str, Any]]:
    xs = [r for r in rows if r.get(by) is not None]
    if len(xs) < 9:
        return []
    xs.sort(key=lambda r: r[by])
    k = len(xs) // 3
    parts = [("lowest third", xs[:k]), ("middle third", xs[k:len(xs) - k]), ("highest third", xs[len(xs) - k:])]
    out = []
    for name, grp in parts:
        d: dict[str, Any] = {"group": name, "n": len(grp), "range": [grp[0][by], grp[-1][by]]}
        for y in ys:
            v = _clean(r.get(y) for r in grp)
            d[y] = {"mean": float(np.mean(v)), "median": float(np.median(v)), "n": len(v)} if v else None
        out.append(d)
    return out


def verdict(c: dict[str, Any], what: str) -> str:
    if c["n"] < MIN_N:
        return f"Too few IPOs with both numbers yet ({c['n']}; need {MIN_N}) to say how {what} relates to the result."
    if c["rho"] is None:
        return f"The {c['n']} IPOs with both numbers do not vary enough in {what} or in the result to measure a relation."
    ci = c["ci"]
    strong = c["p"] < 0.05 and ci and (ci[0] > 0 or ci[1] < 0)
    direction = "move together" if c["rho"] > 0 else "move in opposite directions"
    mag = "strongly" if abs(c["rho"]) >= 0.6 else "moderately" if abs(c["rho"]) >= 0.35 else "only weakly"
    return (f"Across {c['n']} IPOs, {what} and the result {direction} {mag} (rank correlation {c['rho']:+.2f}, 90% range {ci[0]:+.2f} to {ci[1]:+.2f})"
            + (". That is unlikely to be luck alone, but it still does not mean one causes the other." if strong else ". That is within what luck can produce, so treat it as no demonstrated link."))


def study(rows: list[dict[str, Any]]) -> dict[str, Any]:
    listed = [r for r in rows if r["status"] == "listed" and r.get("listing_gain") is not None]
    for r in listed:
        r["log_buzz"] = math.log1p(r["buzz"]) if r.get("has_buzz_data") else None
        r["log_sub"] = math.log(r["subscription"]) if r.get("subscription") and r["subscription"] > 0 else None
    pairs = {
        "gmp": spearman(listed, "gmp_pct", "listing_gain"),
        "subscription": spearman(listed, "log_sub", "listing_gain"),
        "buzz": spearman(listed, "log_buzz", "listing_gain"),
        "news_sentiment": spearman(listed, "news_sentiment", "listing_gain"),
        "posts_sentiment": spearman(listed, "posts_sentiment", "listing_gain"),
        "buzz_after": spearman([r for r in listed if r.get("after_20") is not None], "log_buzz", "after_20"),
        "gmp_after": spearman([r for r in listed if r.get("after_20") is not None], "gmp_pct", "after_20"),
        "listing_after": spearman([r for r in listed if r.get("after_20") is not None], "listing_gain", "after_20"),
    }
    err = _clean(r.get("gmp_error") for r in listed)
    sign = [(r["gmp_pct"] > 0) == (r["listing_gain"] > 0) for r in listed if r.get("gmp_pct") is not None]
    gm = {"n": len(err), "mean_error": float(np.mean(err)) if err else None, "median_abs_error": float(np.median(np.abs(err))) if err else None,
          "direction_hit": float(np.mean(sign)) if sign else None,
          "note": "error = actual listing gain minus the GMP-implied gain (positive: the IPO listed better than the grey market said)."}
    gains = _clean(r["listing_gain"] for r in listed)
    summary = {"listed": len(listed), "mean_listing_gain": float(np.mean(gains)) if gains else None, "median_listing_gain": float(np.median(gains)) if gains else None,
               "share_listed_above_issue": float(np.mean([g > 0 for g in gains])) if gains else None,
               "with_gmp": sum(1 for r in listed if r.get("gmp_pct") is not None), "with_buzz": sum(1 for r in listed if r.get("has_buzz_data")),
               "with_subscription": sum(1 for r in listed if r.get("subscription"))}
    return {"summary": summary, "correlations": pairs,
            "sentences": {"gmp": verdict(pairs["gmp"], "the last GMP before listing"), "subscription": verdict(pairs["subscription"], "how many times the IPO was subscribed"),
                          "buzz": verdict(pairs["buzz"], "the amount of news and posts before listing"),
                          "buzz_after": verdict(pairs["buzz_after"], "pre-listing buzz and the return in the 20 sessions after listing")},
            "gmp_accuracy": gm,
            "by_buzz": terciles([r for r in listed if r.get("log_buzz") is not None], "log_buzz", ("listing_gain", "after_20", "now_vs_listing")),
            "by_gmp": terciles([r for r in listed if r.get("gmp_pct") is not None], "gmp_pct", ("listing_gain", "after_20", "now_vs_listing")),
            "by_subscription": terciles([r for r in listed if r.get("log_sub") is not None], "log_sub", ("listing_gain", "after_20", "now_vs_listing")),
            "min_n": MIN_N}


def all_rows(db: Session) -> list[dict[str, Any]]:
    return [row(db, i, svc.track(db, i)) for i in db.scalars(select(Ipo))]
