"""Swing module, step 2: the event study and the statistics. Hand-built bars for exact rules, simulated accounts for statistical behaviour."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from app.data import calendar as cal
from app.swing import events as evt
from app.swing import stats as st


def ts(y, m, d, hh, mm):
    from datetime import datetime
    return int(datetime(y, m, d, hh, mm, tzinfo=cal.IST).timestamp())


# ---------------- entry session ----------------

def test_entry_session_rules():
    wed = (2026, 3, 4)
    assert evt.entry_session(ts(*wed, 8, 50)) == date(2026, 3, 4)            # before the open: that day's open
    assert evt.entry_session(ts(*wed, 10, 30)) == date(2026, 3, 5)           # during the session: next open (nobody can trade the post's own price)
    assert evt.entry_session(ts(*wed, 16, 0)) == date(2026, 3, 5)            # after the close
    assert evt.entry_session(ts(2026, 3, 6, 16, 0)) == date(2026, 3, 9)      # Friday evening -> Monday
    assert evt.entry_session(ts(2026, 3, 7, 11, 0)) == date(2026, 3, 9)      # Saturday
    assert evt.entry_session(ts(2026, 3, 2, 20, 0)) == date(2026, 3, 4)      # Monday evening: Tuesday 3 March is a holiday, so Wednesday


# ---------------- price frames ----------------

def frame(n=120, seed=0, drift=0.0, vol=0.01, start="2025-06-02", price=100.0, volume=2e6):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n)
    c = price * np.exp(np.cumsum(rng.normal(drift, vol, n)))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.002, n))
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.004, "low": np.minimum(o, c) * 0.996, "close": c, "volume": volume}, index=idx)


def flat(n=60, price=100.0, volume=1e6):
    idx = pd.bdate_range("2025-06-02", periods=n)
    return pd.DataFrame({"open": price, "high": price, "low": price, "close": price, "volume": volume}, index=idx)


def posted(df, i):
    """A post made at 08:30 IST on the date of bar i (so the entry is bar i's open)."""
    d = df.index[i]
    return ts(d.year, d.month, d.day, 8, 30)


def test_forward_returns_are_from_entry_open_to_the_close_of_the_hth_session():
    df = frame(80, seed=1)
    i = 30
    o = evt.outcome({"direction": "bull"}, posted(df, i), df)
    assert o["status"] == "ok" and o["entry_date"] == str(df.index[i].date()) and o["entry_px"] == pytest.approx(df["open"].iloc[i], abs=1e-3)
    assert o["r1"] == pytest.approx(df["close"].iloc[i] / df["open"].iloc[i] - 1, abs=1e-4)
    assert o["r5"] == pytest.approx(df["close"].iloc[i + 4] / df["open"].iloc[i] - 1, abs=1e-4)
    bear = evt.outcome({"direction": "bear"}, posted(df, i), df)
    assert bear["r5"] == o["r5"]                                              # raw returns are the same; the sign is applied in the statistics
    assert evt.outcome({"direction": "neutral"}, posted(df, i), df)["status"] == "no_direction"


def test_a_post_during_the_session_is_entered_at_the_next_open_not_the_same_day():
    df = frame(80, seed=2)
    d = df.index[30]
    o = evt.outcome({"direction": "bull"}, ts(d.year, d.month, d.day, 11, 0), df)
    assert o["entry_date"] == str(df.index[31].date())


def test_nothing_after_the_window_changes_earlier_results():
    """Corrupt the future: the 1, 3 and 5 session results must not change when prices after day 5 are scrambled."""
    df = frame(100, seed=3)
    i = 30
    a = evt.outcome({"direction": "bull"}, posted(df, i), df)
    df2 = df.copy()
    for col in ("open", "high", "low", "close"):
        df2.iloc[i + 5:, df2.columns.get_loc(col)] *= np.linspace(1, 3, len(df2) - i - 5)
    b = evt.outcome({"direction": "bull"}, posted(df2, i), df2)
    for k in ("r1", "r3", "r5", "entry_px", "pre5", "pre20", "vol_pre"):
        assert a[k] == b[k], k
    assert a["r10"] != b["r10"]


def test_immature_horizons_are_none_and_a_too_recent_call_is_not_scored():
    df = frame(40, seed=4)
    o = evt.outcome({"direction": "bull"}, posted(df, 36), df)
    assert o["r1"] is not None and o["r5"] is None and o["mature"] is False
    future = evt.outcome({"direction": "bull"}, ts(2030, 1, 7, 8, 0), df)
    assert future["status"] == "too_recent"
    assert evt.outcome({"direction": "bull"}, posted(df, 3), df)["status"] == "no_prices"            # not enough history before the entry
    assert evt.outcome({"direction": "bull"}, 0, None)["status"] == "no_prices"


# ---------------- target / stop first touch ----------------

def bars(highs, lows, opens=None, closes=None, base=100.0, pre=40):
    n = pre + len(highs)
    idx = pd.bdate_range("2025-06-02", periods=n)
    o = np.full(n, base)
    h, l_, c = o.copy(), o.copy(), o.copy()
    for k, (hh, ll) in enumerate(zip(highs, lows, strict=True)):
        h[pre + k], l_[pre + k] = hh, ll
        o[pre + k] = (opens[k] if opens else base)
        c[pre + k] = (closes[k] if closes else base)
    return pd.DataFrame({"open": o, "high": h, "low": l_, "close": c, "volume": 2e6}, index=idx), pre


def test_target_hit_before_stop_for_a_bullish_call():
    df, e = bars([101, 103, 106, 106], [99.5, 100, 101, 101])
    r = evt.outcome({"direction": "bull", "target": 105, "stop": 97}, posted(df, e), df)
    assert r["hit"] == "target" and r["days_to_hit"] == 3 and r["trade_return"] == pytest.approx(0.05, abs=1e-3)


def test_stop_hit_first_and_a_gap_through_the_stop_fills_at_the_open():
    df, e = bars([101, 101, 101], [99.5, 99.5, 90], opens=[100, 100, 94])
    r = evt.outcome({"direction": "bull", "target": 110, "stop": 97}, posted(df, e), df)
    assert r["hit"] == "stop" and r["trade_return"] == pytest.approx(94 / 100 - 1, abs=1e-3)       # worse than the stop price: it gapped


def test_both_levels_inside_one_bar_is_scored_stop_first_and_flagged():
    df, e = bars([112, 101], [95, 99])
    r = evt.outcome({"direction": "bull", "target": 110, "stop": 96}, posted(df, e), df)
    assert r["hit"] == "stop" and "ambiguous_bar" in r["flags"]


def test_bearish_call_levels_are_mirrored():
    df, e = bars([100.5, 100.5, 100.5], [99, 97, 94])
    r = evt.outcome({"direction": "bear", "target": 95, "stop": 103}, posted(df, e), df)
    assert r["hit"] == "target" and r["days_to_hit"] == 3 and r["trade_return"] == pytest.approx(0.05, abs=1e-3)
    assert r["mfe"] == pytest.approx(0.06, abs=1e-3) and r["mae"] < 0.01


def test_mfe_mae_and_running_trades():
    df, e = bars([102, 108, 104], [99, 98, 101])
    r = evt.outcome({"direction": "bull", "target": 120, "stop": 90}, posted(df, e), df)
    assert r["mfe"] == pytest.approx(0.08, abs=1e-3) and r["mae"] == pytest.approx(-0.02, abs=1e-3)
    assert r["hit"] == "none" and "running" in r["flags"]                    # window not finished: provisional


def test_inconsistent_or_implausible_levels_are_flagged_and_not_scored():
    df, e = bars([101, 103, 106], [99, 100, 101])
    bad = evt.outcome({"direction": "bull", "target": 95, "stop": 105}, posted(df, e), df)
    assert "levels_inconsistent" in bad["flags"] and "hit" not in bad
    typo = evt.outcome({"direction": "bull", "target": 1050, "stop": 970}, posted(df, e), df)       # an extra zero
    assert "levels_implausible" in typo["flags"] and "hit" not in typo


# ---------------- small-cap realities ----------------

def test_a_call_locked_at_the_upper_circuit_cannot_be_bought():
    df = flat()
    df.iloc[45, df.columns.get_loc("open")] = df.iloc[45, df.columns.get_loc("high")] = df.iloc[45, df.columns.get_loc("low")] = df.iloc[45, df.columns.get_loc("close")] = 105.0
    r = evt.outcome({"direction": "bull"}, posted(df, 45), df)
    assert r["status"] == "unfillable" and "circuit_locked_at_open" in r["flags"]
    short = evt.outcome({"direction": "bear"}, posted(df, 45), df)                # the same bar is not a barrier for a short call
    assert short["status"] == "ok"


def test_a_stated_entry_zone_that_price_never_reaches_means_not_filled():
    df = flat(price=100)
    r = evt.outcome({"direction": "bull", "entry_lo": 90, "entry_hi": 92}, posted(df, 40), df)
    assert r["status"] == "not_filled" and r["zone_touched"] is False
    ok = evt.outcome({"direction": "bull", "entry_lo": 99, "entry_hi": 101}, posted(df, 40), df)
    assert ok["status"] == "ok" and ok["zone_touched"] is True and ok["gap_vs_entry"] == pytest.approx(0.0, abs=1e-6)


def test_illiquid_stocks_and_pump_patterns_are_flagged():
    df = flat(price=20, volume=1e6)                                           # about Rs 2 crore a day
    assert "liquidity_low" not in evt.outcome({"direction": "bull"}, posted(df, 40), df)["flags"]
    thin = flat(price=20, volume=2e4)
    r = evt.outcome({"direction": "bull"}, posted(thin, 40), thin)
    assert "liquidity_low" in r["flags"] and r["cap_bucket"] == "micro"
    pump = flat(price=20, volume=1e5)
    pump.iloc[36:40, pump.columns.get_loc("close")] = [21, 22, 23, 24]
    pump.iloc[39, pump.columns.get_loc("volume")] = 8e5
    p = evt.outcome({"direction": "bull"}, posted(pump, 40), pump)
    assert "pump_suspect" in p["flags"] and "chased_a_move" in p["flags"]


def test_cap_bucket_uses_market_cap_when_known():
    assert evt.cap_bucket(30_000e7, None) == "large_mid" and evt.cap_bucket(5_000e7, None) == "small" and evt.cap_bucket(500e7, None) == "micro"
    assert evt.cap_bucket(None, 1e9) == "large_mid" and evt.cap_bucket(None, None) == "unknown"


def test_matched_baseline_removes_the_drift_of_a_trending_stock():
    df = frame(300, seed=5, drift=0.004, vol=0.006)                            # a steadily rising stock: nearly every call 'wins'
    r = evt.outcome({"direction": "bull"}, posted(df, 150), df)
    assert r["basehit_10"] > 0.75 and r["base_10"] > 0.02                      # random days also win, so a win is nothing special
    bear = evt.outcome({"direction": "bear"}, posted(df, 150), df)
    assert bear["base_10"] < 0


def test_benchmark_excess_is_direction_adjusted():
    df, bench = frame(100, seed=6), frame(100, seed=7)
    r = evt.outcome({"direction": "bull"}, posted(df, 30), df, {"nifty": bench})
    b = bench["close"].iloc[30 + 4] / bench["open"].iloc[30] - 1
    assert r["ex_nifty_5"] == pytest.approx(r["r5"] - b, abs=1e-4)
    rb = evt.outcome({"direction": "bear"}, posted(df, 30), df, {"nifty": bench})
    assert rb["ex_nifty_5"] == pytest.approx(-(rb["r5"] - b), abs=1e-4)


# ---------------- statistics ----------------

def sim_rows(author, n, skill, seed, h=10, prices=None):
    """n calls on random stocks; `skill` is the probability the call direction matches the realised move over the next h sessions."""
    rng = np.random.default_rng(seed)
    out = []
    for _k in range(n):
        sym = f"S{rng.integers(0, 40)}"
        df = prices[sym]
        i = int(rng.integers(30, len(df) - 30))
        fwd = df["close"].iloc[i + h - 1] / df["open"].iloc[i] - 1
        good = np.sign(fwd) if fwd != 0 else 1
        direction = ("bull" if good > 0 else "bear") if rng.random() < skill else ("bear" if good > 0 else "bull")
        o = evt.outcome({"direction": direction}, posted(df, i), df)
        if o["status"] == "ok":
            out.append({**o, "author": author, "symbol": sym, "direction": direction, "entry_date": o["entry_date"], "confidence": 0.8, "retrospective": False, "call_flags": []})
    return out


@pytest.fixture(scope="module")
def prices():
    return {f"S{k}": frame(400, seed=100 + k, drift=0.0003, vol=0.015, volume=3e6) for k in range(40)}


def test_pure_chance_callers_are_not_called_skilled(prices):
    rows = [r for a in range(25) for r in sim_rows(f"noise{a}", 60, 0.5, 1000 + a, prices=prices)]
    rep = st.author_report(rows, reps=1500)
    testable = [r for r in rep if r["events"] >= st.MIN_EVENTS]
    assert len(testable) >= 15
    wins = [r for r in rep if r["verdict"] == "demonstrated edge"]
    assert len(wins) <= 1                                                     # corrected for testing 25 accounts at once
    assert sum(1 for r in testable if r["p"] < 0.05) <= 5                      # uncorrected: about 5% of 25 would look 'significant'


def test_a_genuinely_skilled_caller_is_detected(prices):
    skilled = sim_rows("pro", 90, 0.75, 7, prices=prices)
    noise = [r for a in range(6) for r in sim_rows(f"n{a}", 60, 0.5, 2000 + a, prices=prices)]
    rep = {r["author"]: r for r in st.author_report(skilled + noise, reps=3000)}
    assert rep["pro"]["verdict"] == "demonstrated edge" and rep["pro"]["ci_low"] > 0 and rep["pro"]["shrunk_excess"] > 0
    assert rep["pro"]["win_rate"] > rep["pro"]["base_win_rate"]


def test_a_lucky_streak_on_a_small_sample_is_insufficient_not_a_champion(prices):
    streak = sim_rows("lucky", 12, 1.0, 3, prices=prices)
    rep = {r["author"]: r for r in st.author_report(streak + sim_rows("big", 80, 0.5, 4, prices=prices), reps=1000)}
    assert rep["lucky"]["verdict"] == "insufficient sample"
    assert rep["lucky"]["shrunk_excess"] < rep["lucky"]["mean_excess"]         # pulled toward the group


def test_calls_on_the_same_stock_in_the_same_week_are_one_event():
    base = {"author": "a", "symbol": "X", "direction": "bull", "status": "ok", "r10": 0.05, "base_10": 0.0, "basehit_10": 0.5, "confidence": 0.9, "retrospective": False}
    rows = [{**base, "entry_date": "2026-03-04"}, {**base, "entry_date": "2026-03-05"}, {**base, "entry_date": "2026-03-06"}, {**base, "entry_date": "2026-03-16"}]
    assert len(st.clusters(rows, 10)) == 2


def test_exclusions_keep_retrospective_pumped_illiquid_and_unfilled_calls_out_of_official_numbers():
    base = {"author": "a", "symbol": "X", "direction": "bull", "status": "ok", "confidence": 0.9, "retrospective": False, "flags": [], "call_flags": []}
    assert st.exclusion_reason(base) is None
    assert st.exclusion_reason({**base, "retrospective": True}) == "retrospective capture"
    assert st.exclusion_reason({**base, "flags": ["pump_suspect"]}) == "pump suspect"
    assert st.exclusion_reason({**base, "flags": ["liquidity_low"]}) == "too illiquid"
    assert st.exclusion_reason({**base, "call_flags": ["fno_call"]}) == "options/futures call"
    assert st.exclusion_reason({**base, "status": "unfillable"}).startswith("unfillable")
    assert st.exclusion_reason({**base, "confidence": 0.1}) == "low-confidence extraction"


def test_benjamini_hochberg_and_shrinkage_behave():
    q = st.bh([0.001, 0.01, 0.04, 0.5])
    assert q[0] == pytest.approx(0.004) and q == sorted(q) and all(0 <= v <= 1 for v in q)
    means, ns, var = [0.05, 0.0, -0.02, 0.01], [5, 200, 100, 150], [0.04, 0.04, 0.04, 0.04]
    sh = st.shrink(means, ns, var)
    assert abs(sh[0]) < abs(means[0]) and abs(sh[1] - means[1]) < 0.01


def test_crowd_signal_compares_consensus_calls_with_single_account_calls():
    rows = []
    rng = np.random.default_rng(0)
    for k in range(30):
        for who in ("a", "b"):
            rows.append({"author": who, "symbol": f"C{k}", "direction": "bull", "status": "ok", "entry_date": "2026-03-04", "r10": 0.03 + rng.normal(0, 0.01), "base_10": 0.0,
                         "confidence": 0.9, "retrospective": False, "flags": [], "call_flags": []})
    for k in range(30):
        rows.append({"author": "a", "symbol": f"D{k}", "direction": "bull", "status": "ok", "entry_date": "2026-03-04", "r10": rng.normal(0, 0.01), "base_10": 0.0,
                     "confidence": 0.9, "retrospective": False, "flags": [], "call_flags": []})
    c = st.crowd_signal(rows)
    assert c["consensus_events"] == 30 and c["solo_events"] == 30 and c["consensus_mean"] > c["solo_mean"] and c["p"] < 0.01


def test_compute_all_writes_outcomes_and_refreshes_only_incomplete_ones():
    import json

    from app.data import db as dbmod
    from app.data.models import CallOutcome, Signal, SignalCall
    from app.data.prices import upsert_prices
    from app.swing import ingest as ing
    dbmod.init_engine("sqlite:///:memory:")
    s = next(dbmod.get_session())
    idx = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=200, tz="UTC")
    c = 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, 200)))
    upsert_prices(s, "TCS", "1d", pd.DataFrame({"open": c, "high": c * 1.01, "low": c * 0.99, "close": c, "adj_close": c, "volume": 3e6}, index=idx), "t")
    when = int(idx[150].timestamp()) - 3600 * 24
    ing.ingest(s, [{"handle": "al", "posted_at": when, "text": "Buy $TCS target 120 sl 90", "post_id": "1"}], "paste", when + 3600)
    r1 = evt.compute_all(s)
    assert r1["computed"] == 1 and s.query(CallOutcome).one().status == "ok"
    pl = json.loads(s.query(CallOutcome).one().payload)
    assert pl["mature"] is True and pl["r20"] is not None
    assert evt.compute_all(s)["skipped"] == 1                                    # complete: left alone
    assert s.query(Signal).count() == 1 and s.query(SignalCall).count() == 1
