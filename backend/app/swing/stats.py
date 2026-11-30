"""Did an account's calls beat chance? Statistics built to avoid the usual ways of fooling yourself.

  * Only independent events count: calls on the same stock in the same week (by one author, or by everyone in the crowd test) are ONE event.
  * The yardstick is the excess over what the SAME stock did on random other days (matched baseline), not the raw return.
  * Confidence intervals and p-values come from a bootstrap over events.
  * You track many accounts, so the best-looking one is lucky by construction: p-values are corrected (Benjamini-Hochberg for the table,
    Bonferroni for the "demonstrated edge" verdict) and each account's estimate is shrunk toward the group (empirical Bayes).
  * Retrospective captures, pump suspects, illiquid, index/options and intraday calls are kept out of the official numbers (and counted).
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from typing import Any

import numpy as np
from scipy import stats as sp

MIN_EVENTS = 30
SKEPTICAL_TAU = 0.01
H_DEFAULT = 10
EXCLUDE_FLAGS = {"liquidity_low", "pump_suspect", "intraday", "index_call", "fno_call", "levels_inconsistent_all", "name_match_only", "thin_entry_day"}


def exclusion_reason(row: dict[str, Any], official: bool = True) -> str | None:
    """Why a call is not in the official statistics (None = included)."""
    if row["status"] != "ok":
        return {"unfillable": "unfillable (locked at the circuit)", "not_filled": "stated entry never reached", "too_recent": "too recent to measure",
                "no_prices": "no price data"}.get(row["status"], row["status"])
    if row.get("retrospective") and official:
        return "retrospective capture"
    flags = set(row.get("flags", [])) | set(row.get("call_flags", []))
    for f, why in (("pump_suspect", "pump suspect"), ("liquidity_low", "too illiquid"), ("intraday", "intraday call"), ("index_call", "index call"), ("fno_call", "options/futures call"),
                   ("name_match_only", "stock only guessed from its name"), ("thin_entry_day", "thin entry day")):
        if f in flags:
            return why
    if row.get("confidence", 1) < 0.3:
        return "low-confidence extraction"
    return None


def excess(row: dict[str, Any], h: int) -> float | None:
    """Direction-adjusted return minus what the same stock did on random other days (the matched baseline)."""
    r, b = row.get(f"r{h}"), row.get(f"base_{h}")
    if r is None or b is None:
        return None
    s = 1 if row["direction"] == "bull" else -1
    return s * r - b


def week_key(d: str) -> str:
    y, w, _ = date.fromisoformat(d).isocalendar()
    return f"{y}-{w:02d}"


def clusters(rows: list[dict[str, Any]], h: int, per_author: bool = True) -> list[dict[str, Any]]:
    """One value per (author, stock, week): the mean of the calls inside it."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        x = excess(r, h)
        if x is None:
            continue
        groups[(r["author"] if per_author else "", r["symbol"], week_key(r["entry_date"]))].append({**r, "x": x})
    out = []
    for k, g in groups.items():
        s = 1 if g[0]["direction"] == "bull" else -1
        out.append({"key": k, "date": min(m["entry_date"] for m in g), "x": float(np.mean([m["x"] for m in g])), "raw": float(np.mean([s * m[f"r{h}"] for m in g])),
                    "win": float(np.mean([s * m[f"r{h}"] > 0 for m in g])), "base_win": float(np.mean([m.get(f"basehit_{h}", np.nan) for m in g])), "n": len(g)})
    out.sort(key=lambda c: c["date"])
    return out


def boot_mean(x: np.ndarray, reps: int = 4000, seed: int = 0) -> dict[str, float]:
    """Mean, 90% interval, and one-sided p-value (share of zero-mean worlds with a mean at least this high)."""
    x = np.asarray(x, float)
    rng = np.random.default_rng(seed)
    n = len(x)
    idx = rng.integers(0, n, (reps, n))
    boots = x[idx].mean(axis=1)
    null = (x - x.mean())[idx].mean(axis=1)
    m = float(x.mean())
    return {"mean": m, "ci_low": float(np.percentile(boots, 5)), "ci_high": float(np.percentile(boots, 95)), "p": float((np.sum(null >= m) + 1) / (reps + 1))}


def bh(pvals: list[float]) -> list[float]:
    """Benjamini-Hochberg adjusted p-values (q-values), in the original order."""
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, pvals[i] * m / rank)
        q[i] = prev
    return [float(v) for v in q]


def shrink(means: list[float], ns: list[int], within_var: list[float]) -> list[float]:
    """Empirical-Bayes shrinkage toward the group mean: small samples are pulled hard, large ones barely."""
    ok = [i for i, n in enumerate(ns) if n >= 3 and within_var[i] > 0]
    if len(ok) < 3:
        # too few accounts to learn the spread of skill: use a sceptical prior (average caller is at chance, real skill is small and rare)
        mu0, tau2 = 0.0, SKEPTICAL_TAU ** 2
        sig2 = float(np.mean([within_var[i] for i in ok])) if ok else 0.0004
    else:
        mu0 = float(np.average([means[i] for i in ok], weights=[ns[i] for i in ok]))
        sig2 = float(np.mean([within_var[i] for i in ok]))
        between = float(np.var([means[i] for i in ok], ddof=1) - np.mean([within_var[i] / ns[i] for i in ok]))
        tau2 = max(between, 1e-12)
    out = []
    for m, n, w in zip(means, ns, within_var, strict=True):
        v = (w if w > 0 else sig2) / max(n, 1)
        out.append(float((m / v + mu0 / tau2) / (1 / v + 1 / tau2)))
    return out


def author_report(rows: list[dict[str, Any]], h: int = H_DEFAULT, reps: int = 4000) -> list[dict[str, Any]]:
    """rows: one dict per call, carrying outcome fields plus author, symbol, direction, entry_date, status, flags, retrospective, confidence."""
    by_author: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_author[r["author"]].append(r)
    reports = []
    for author, rs in by_author.items():
        reasons: dict[str, int] = defaultdict(int)
        official = []
        for r in rs:
            why = exclusion_reason(r)
            if why:
                reasons[why] += 1
            else:
                official.append(r)
        cl = clusters(official, h)
        rep: dict[str, Any] = {"author": author, "calls": len(rs), "included": len(official), "events": len(cl), "excluded": dict(reasons),
                               "retrospective": sum(1 for r in rs if r.get("retrospective"))}
        if len(cl) >= 3:
            x = np.array([c["x"] for c in cl])
            b = boot_mean(x, reps, seed=int(hashlib.sha1(author.encode()).hexdigest()[:6], 16))
            rep.update(mean_excess=b["mean"], ci_low=b["ci_low"], ci_high=b["ci_high"], p=b["p"], within_var=float(np.var(x, ddof=1)),
                       mean_raw=float(np.mean([c["raw"] for c in cl])), win_rate=float(np.mean([c["win"] for c in cl])), base_win_rate=float(np.nanmean([c["base_win"] for c in cl])))
            half = len(cl) // 2
            if half >= 10:
                rep["earlier_excess"], rep["recent_excess"] = float(x[:half].mean()), float(x[half:].mean())
        else:
            rep.update(mean_excess=None, ci_low=None, ci_high=None, p=None, within_var=0.0, mean_raw=None, win_rate=None, base_win_rate=None)
        tl = [r for r in official if r.get("trade_return") is not None and r.get("hit") in ("target", "stop", "none")]
        if tl:
            rep["target_rate"] = float(np.mean([r["hit"] == "target" for r in tl]))
            rep["stop_rate"] = float(np.mean([r["hit"] == "stop" for r in tl]))
            rep["mean_trade_return"] = float(np.mean([r["trade_return"] for r in tl]))
        reports.append(rep)
    testable = [r for r in reports if r["p"] is not None and r["events"] >= MIN_EVENTS]
    q = bh([r["p"] for r in testable])
    for r, qv in zip(testable, q, strict=True):
        r["q"] = qv
    m = max(len(testable), 1)
    for r in reports:
        r.setdefault("q", None)
        r["p_bonferroni"] = None if r["p"] is None else min(1.0, r["p"] * m)
    ok = [r for r in reports if r["mean_excess"] is not None]
    sh = shrink([r["mean_excess"] for r in ok], [r["events"] for r in ok], [r["within_var"] for r in ok])
    for r, v in zip(ok, sh, strict=True):
        r["shrunk_excess"] = v
    for r in reports:
        r.setdefault("shrunk_excess", None)
        r["verdict"] = verdict(r)
    reports.sort(key=lambda r: (-(r["shrunk_excess"] if r["shrunk_excess"] is not None else -9), -r["events"]))
    return reports


def verdict(r: dict[str, Any]) -> str:
    if r["events"] < MIN_EVENTS or r["mean_excess"] is None:
        return "insufficient sample"
    if r["p_bonferroni"] is not None and r["p_bonferroni"] <= 0.05 and r["mean_excess"] > 0 and r["ci_low"] > 0:
        return "demonstrated edge"
    if r["ci_high"] < 0:
        return "worse than chance"
    return "no demonstrated edge"


def overall(rows: list[dict[str, Any]], h: int = H_DEFAULT) -> dict[str, Any]:
    """Everyone together: the reality check. If the average tracked account has no edge, following the crowd of callers has no edge."""
    inc = [r for r in rows if exclusion_reason(r) is None]
    cl = clusters(inc, h, per_author=False)
    if len(cl) < 5:
        return {"events": len(cl), "calls": len(rows), "included": len(inc), "note": "Not enough independent events yet."}
    b = boot_mean(np.array([c["x"] for c in cl]), 4000)
    return {"events": len(cl), "calls": len(rows), "included": len(inc), "mean_excess": b["mean"], "ci_low": b["ci_low"], "ci_high": b["ci_high"], "p": b["p"],
            "mean_raw": float(np.mean([c["raw"] for c in cl])), "win_rate": float(np.mean([c["win"] for c in cl])), "base_win_rate": float(np.nanmean([c["base_win"] for c in cl]))}


def crowd_signal(rows: list[dict[str, Any]], h: int = H_DEFAULT, days: int = 3) -> dict[str, Any]:
    """Do stocks that SEVERAL different accounts call within a few days do better than ones a single account calls?"""
    inc = [r for r in rows if exclusion_reason(r) is None and excess(r, h) is not None]
    by_sym: dict[tuple, list[dict]] = defaultdict(list)
    for r in inc:
        by_sym[(r["symbol"], r["direction"])].append(r)
    consensus: list[float] = []
    solo: list[float] = []
    for (_, _), rs in by_sym.items():
        rs.sort(key=lambda r: r["entry_date"])
        used: set[int] = set()
        for i, r in enumerate(rs):
            if i in used:
                continue
            grp = [j for j, q in enumerate(rs) if abs((date.fromisoformat(q["entry_date"]) - date.fromisoformat(r["entry_date"])).days) <= days]
            authors = {rs[j]["author"] for j in grp}
            xs = [excess(rs[j], h) for j in grp]
            (consensus if len(authors) >= 2 else solo).append(float(np.mean(xs)))
            used.update(grp)
    out: dict[str, Any] = {"consensus_events": len(consensus), "solo_events": len(solo)}
    if len(consensus) >= 5 and len(solo) >= 5:
        c, s = np.array(consensus), np.array(solo)
        t = sp.mannwhitneyu(c, s, alternative="greater")
        out.update(consensus_mean=float(c.mean()), solo_mean=float(s.mean()), p=float(t.pvalue))
    else:
        out["note"] = "Needs at least 5 consensus and 5 single-account events."
    return out


def rows_from_db(db) -> list[dict[str, Any]]:  # type: ignore[no-untyped-def]
    """Flatten calls + outcomes + authors into the row dicts used above."""
    from app.data.models import CallOutcome, Signal, SignalAuthor, SignalCall
    q = (db.query(SignalCall, Signal, SignalAuthor, CallOutcome).join(Signal, Signal.id == SignalCall.signal_id).join(SignalAuthor, SignalAuthor.id == Signal.author_id)
         .outerjoin(CallOutcome, CallOutcome.call_id == SignalCall.id))
    rows = []
    for call, sig, au, oc in q:
        pl = json.loads(oc.payload) if oc else {}
        rows.append({**pl, "status": oc.status if oc else "pending", "call_id": call.id, "signal_id": sig.id, "author": au.handle, "symbol": call.symbol, "direction": call.direction,
                     "confidence": call.confidence, "retrospective": bool(sig.retrospective), "posted_at": sig.posted_at, "url": sig.url, "text": sig.text,
                     "entry_lo": call.entry_lo, "entry_hi": call.entry_hi, "target": call.target, "stop": call.stop, "call_flags": json.loads(call.flags or "[]"),
                     "kind": sig.kind, "tracked": bool(au.tracked), "source": sig.source, "entry_date": pl.get("entry_date", "")})
    return [r for r in rows if r["kind"] == "call"]
