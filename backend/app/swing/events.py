"""Event study: what did the price do after a call?

Rules that keep the answer honest (all tested):
  * ENTRY is the open of the next tradable session after the post (never the price at the post, which nobody could have traded).
  * Returns are measured from that open to the close of the h-th session (h = 1, 3, 5, 10, 20), direction-adjusted so a bearish call
    that falls counts as a gain.
  * Target / stop "first touch" uses daily highs and lows. If both levels sit inside one bar the order is unknowable and it is scored
    stop-first (conservative) and flagged. A gap through a level fills at the open, the worse price.
  * Every call is compared with what the SAME stock did over random other start dates (so an uptrending stock does not make every
    caller look good) and with the market index.
  * Nothing after the measured window is used for earlier horizons.
"""
from __future__ import annotations

import time
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.data import calendar as cal

HORIZONS = (1, 3, 5, 10, 20)
DEFAULT_WINDOW = 15
LIQUIDITY_FLOOR = 1e7            # Rs 1 crore average daily traded value
THIN = 2e7
CIRCUIT_GAP = 0.045
BENCHES = {"nifty": "NIFTY 50", "smallcap": "NIFTY SMALLCAP 100"}


def entry_session(posted_utc: int) -> date:
    """The session whose OPEN a follower could first trade at: same day if posted before 09:15 on a trading day, otherwise the next trading day."""
    ist = datetime.fromtimestamp(posted_utc, cal.IST)
    d = ist.date()
    if cal.is_trading_day(d) and ist.time() < cal.OPEN_T:
        return d
    return cal.next_trading_day(d)


def cap_bucket(market_cap_inr: float | None, adv: float | None) -> str:
    """Large/mid, small or micro cap. Uses market cap (rupees, in crore thresholds 25,000 and 2,000) when known, else traded value as a rough guide."""
    if market_cap_inr:
        cr = market_cap_inr / 1e7
        return "large_mid" if cr >= 25_000 else "small" if cr >= 2_000 else "micro"
    if adv is None:
        return "unknown"
    return "large_mid" if adv >= 5e8 else "small" if adv >= 3e7 else "micro"


def daily_frame(db: Session, symbol: str) -> pd.DataFrame | None:
    """Adjusted daily OHLCV indexed by naive IST calendar date."""
    from app.data.prices import apply_adjustment, load_prices
    p = load_prices(db, symbol, "1d")
    if p.empty:
        return None
    a = apply_adjustment(p)
    idx = pd.to_datetime(a.index, unit="s", utc=True).tz_convert("Asia/Kolkata").tz_localize(None).normalize()
    df = pd.DataFrame({"open": a["open"].to_numpy(), "high": a["high"].to_numpy(), "low": a["low"].to_numpy(), "close": a["close"].to_numpy(), "volume": a["volume"].to_numpy()}, index=idx)
    return df[~df.index.duplicated(keep="last")].sort_index()


_fwd_cache: dict[tuple, np.ndarray] = {}


def _forward(df: pd.DataFrame, h: int) -> np.ndarray:
    key = (id(df), len(df), str(df.index[-1]), float(df["close"].iloc[-1]), h)      # id() alone can be reused after a frame is freed
    if key not in _fwd_cache:
        o, c = df["open"].to_numpy(float), df["close"].to_numpy(float)
        out = np.full(len(df), np.nan)
        if len(df) >= h:
            out[: len(df) - h + 1] = c[h - 1:] / o[: len(df) - h + 1] - 1
        if len(_fwd_cache) > 500:
            _fwd_cache.clear()
        _fwd_cache[key] = out
    return _fwd_cache[key]


def _bench_return(b: pd.DataFrame | None, d0: pd.Timestamp, d1: pd.Timestamp) -> float | None:
    if b is None or len(b) < 5:
        return None
    i0 = b.index.searchsorted(d0)
    i1 = b.index.searchsorted(d1, side="right") - 1
    if i0 >= len(b) or i1 < i0 or b.index[i0] - d0 > pd.Timedelta(days=5):
        return None
    return float(b["close"].iloc[i1] / b["open"].iloc[i0] - 1)


def outcome(call: dict[str, Any], posted_at: int, df: pd.DataFrame | None, benches: dict[str, pd.DataFrame | None] | None = None,
            market_cap: float | None = None) -> dict[str, Any]:
    """Pure function: one call + price history -> result dict. `status` says whether it can be scored at all."""
    res: dict[str, Any] = {"status": "ok", "flags": []}
    if call["direction"] not in ("bull", "bear"):
        return {"status": "no_direction", "flags": []}
    s = 1 if call["direction"] == "bull" else -1
    if df is None or len(df) < 30:
        return {"status": "no_prices", "flags": []}
    d0 = entry_session(posted_at)
    e = int(df.index.searchsorted(pd.Timestamp(d0)))
    if e >= len(df):
        return {"status": "too_recent", "flags": [], "entry_date": str(d0)}
    if (df.index[e].date() - d0).days > 5 or e < 6:
        return {"status": "no_prices", "flags": ["price_gap"], "entry_date": str(d0)}
    o, h, lo, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    n = len(df)
    entry = float(o[e])
    res.update(entry_date=str(df.index[e].date()), entry_px=round(entry, 4), last_bar=str(df.index[-1].date()), last_close=round(float(c[-1]), 4), sessions_since_entry=int(n - e))
    prev = float(c[e - 1])
    gap = entry / prev - 1
    if h[e] == lo[e] and abs(gap) >= CIRCUIT_GAP and ((s > 0 and gap > 0) or (s < 0 and gap < 0)):
        return {**res, "status": "unfillable", "flags": ["circuit_locked_at_open"]}
    tv = c[max(0, e - 20):e] * v[max(0, e - 20):e]
    adv = float(tv.mean()) if len(tv) >= 5 else None
    res["adv_value"] = adv
    res["cap_bucket"] = cap_bucket(market_cap, adv)
    if adv is not None and adv < LIQUIDITY_FLOOR:
        res["flags"].append("liquidity_low")
    if c[e] * v[e] < 1e6:
        res["flags"].append("thin_entry_day")
    lo_z, hi_z = call.get("entry_lo"), call.get("entry_hi")
    if lo_z is not None and hi_z is not None:
        mid = (lo_z + hi_z) / 2
        if not (0.6 < entry / mid < 1.6):
            res["flags"].append("levels_implausible")
        else:
            res["gap_vs_entry"] = round(s * (entry / mid - 1), 4)
            visited = bool(np.any((lo[e:e + 5] <= hi_z) & (h[e:e + 5] >= lo_z)))
            res["zone_touched"] = visited
            if not visited:
                return {**res, "status": "not_filled"}
    # forward returns
    base_dir = {}
    for hh in HORIZONS:
        j = e + hh - 1
        if j < n:
            r = float(c[j] / entry - 1)
            res[f"r{hh}"] = round(r, 5)
            for name, b in (benches or {}).items():
                br = _bench_return(b, df.index[e], df.index[j])
                res[f"ex_{name}_{hh}"] = None if br is None else round(s * (r - br), 5)
        else:
            res[f"r{hh}"] = None
        fw = _forward(df, hh)
        mask = np.ones(n, bool)
        mask[max(0, e - hh): e + hh] = False
        vals = s * fw[mask]
        vals = vals[~np.isnan(vals)]
        if len(vals) >= 60:
            base_dir[hh] = (float(vals.mean()), float((vals > 0).mean()))
    for hh, (m, hit) in base_dir.items():
        res[f"base_{hh}"] = round(m, 5)
        res[f"basehit_{hh}"] = round(hit, 4)
    # swing window: MFE / MAE and target / stop first touch
    W = int(min(max(call.get("horizon_days") or DEFAULT_WINDOW, 3), 30))
    end = min(e + W, n)
    res["window"] = W
    res["mature"] = e + W <= n
    wh, wl = h[e:end], lo[e:end]
    if s > 0:
        res["mfe"], res["mae"] = round(float(wh.max() / entry - 1), 5), round(float(wl.min() / entry - 1), 5)
    else:
        res["mfe"], res["mae"] = round(float(1 - wl.min() / entry), 5), round(float(1 - wh.max() / entry), 5)
    tgt, stp = call.get("target"), call.get("stop")
    ref = (lo_z + hi_z) / 2 if lo_z is not None and hi_z is not None else entry
    ok_levels = True
    for lvl in (tgt, stp):
        if lvl is not None and not (0.4 < lvl / entry < 2.5):
            ok_levels = False
            res["flags"].append("levels_implausible")
    if tgt is not None and ((s > 0 and tgt <= ref) or (s < 0 and tgt >= ref)):
        ok_levels = False
        res["flags"].append("levels_inconsistent")
    if stp is not None and ((s > 0 and stp >= ref) or (s < 0 and stp <= ref)):
        ok_levels = False
        res["flags"].append("levels_inconsistent")
    if (tgt is not None or stp is not None) and ok_levels:
        hit, exit_px, days = "none", None, None
        for i in range(e, end):
            if s > 0:
                st = stp is not None and lo[i] <= stp
                tg = tgt is not None and h[i] >= tgt
                st_px, tg_px = (min(o[i], stp) if st else None), (max(o[i], tgt) if tg else None)
            else:
                st = stp is not None and h[i] >= stp
                tg = tgt is not None and lo[i] <= tgt
                st_px, tg_px = (max(o[i], stp) if st else None), (min(o[i], tgt) if tg else None)
            if st and tg:
                hit, exit_px, days = "stop", st_px, i - e + 1
                res["flags"].append("ambiguous_bar")
                break
            if st:
                hit, exit_px, days = "stop", st_px, i - e + 1
                break
            if tg:
                hit, exit_px, days = "target", tg_px, i - e + 1
                break
        res["hit"] = hit
        res["days_to_hit"] = days
        if exit_px is None and end > e:
            exit_px = float(c[end - 1])
            if not res["mature"]:
                res["flags"].append("running")
        if exit_px is not None:
            res["trade_return"] = round(float(s * (exit_px / entry - 1)), 5)
    # before and after context
    res["pre5"] = round(float(c[e - 1] / c[e - 6] - 1), 5)
    res["pre20"] = round(float(c[e - 1] / c[e - 21] - 1), 5) if e >= 21 else None
    basev = float(np.mean(v[max(0, e - 21):e - 1])) if e >= 6 else 0.0
    res["vol_pre"] = round(float(v[e - 1] / basev), 2) if basev > 0 else None
    post = v[e:min(e + 3, n)]
    res["vol_post"] = round(float(post.mean() / basev), 2) if basev > 0 and len(post) else None
    j2 = min(e + 1, n - 1)
    post_move = float(s * (c[j2] / entry - 1))
    low_liq = adv is not None and adv < THIN
    pre_run = s * res["pre5"] >= 0.10 and (res["vol_pre"] or 0) >= 2.5
    post_spike = post_move >= 0.12 and (res["vol_post"] or 0) >= 4
    if low_liq and (pre_run or post_spike):
        res["flags"].append("pump_suspect")
    if s * res["pre5"] >= 0.08:
        res["flags"].append("chased_a_move")
    res["flags"] = sorted(set(res["flags"]))
    return res


def compute_all(db: Session, now: int | None = None, only_stale: bool = True) -> dict[str, int]:
    """Compute (or refresh) outcomes for every extracted call. Calls whose window was incomplete are refreshed when new bars arrive."""
    import json

    from app.data.models import CallOutcome, Signal, SignalCall
    now = now or int(time.time())
    frames: dict[str, pd.DataFrame | None] = {}
    caps: dict[str, float | None] = {}
    from app.data.models import FundamentalsSnapshot
    for sym, payload in db.query(FundamentalsSnapshot.symbol, FundamentalsSnapshot.payload):
        try:
            caps[sym] = json.loads(payload).get("market_cap")
        except ValueError:
            caps[sym] = None
    benches = {k: daily_frame(db, v) for k, v in BENCHES.items()}
    out = {"computed": 0, "skipped": 0}
    existing = {o.call_id: o for o in db.query(CallOutcome)}
    rows = db.query(SignalCall, Signal).join(Signal, Signal.id == SignalCall.signal_id).all()
    for call, sig in rows:
        old = existing.get(call.id)
        frame = frames.setdefault(call.symbol, daily_frame(db, call.symbol))
        last = str(frame.index[-1].date()) if frame is not None and len(frame) else None
        if only_stale and old is not None:
            pl = json.loads(old.payload)
            done = old.status in ("unfillable", "not_filled", "no_direction") or (old.status == "ok" and pl.get("mature") and pl.get("r20") is not None)
            if done or (pl.get("last_bar") == last and old.status != "no_prices"):
                out["skipped"] += 1
                continue
        flags = json.loads(call.flags or "[]")
        res = outcome({"direction": call.direction, "entry_lo": call.entry_lo, "entry_hi": call.entry_hi, "target": call.target, "stop": call.stop, "horizon_days": call.horizon_days},
                      sig.posted_at, frame, benches, caps.get(call.symbol))
        res["call_flags"] = flags
        if old is None:
            old = CallOutcome(call_id=call.id)
            db.add(old)
        old.computed_at, old.status, old.payload = now, res.pop("status"), json.dumps(res)
        out["computed"] += 1
    db.commit()
    return out
