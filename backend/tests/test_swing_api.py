"""Swing module API: capture, scoring, feed, leaderboard, author pages, privacy controls."""
import time
from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from app.data import calendar as cal
from app.data import db as dbmod
from app.data.prices import upsert_prices

NOW = int(time.time())


def prices(symbol, seed, n=260, drift=0.0004, vol=0.015, volume=3e6):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=n, tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(drift, vol, n)))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.004, "low": np.minimum(o, c) * 0.996, "close": c, "adj_close": c, "volume": volume}, index=idx)


@pytest.fixture
def db():
    dbmod.init_engine("sqlite:///:memory:")
    s = next(dbmod.get_session())
    for k, sym in enumerate(["TCS", "INFY", "SBIN", "PAYTM", "NIFTY 50", "NIFTY SMALLCAP 100"]):
        upsert_prices(s, sym, "1d", prices(sym, k), "t")
    return s


def session_ts(days_ago: int, hh=8, mm=30) -> int:
    d = pd.bdate_range(end=pd.Timestamp.now().normalize(), periods=days_ago + 1)[0]
    return int(datetime(d.year, d.month, d.day, hh, mm, tzinfo=cal.IST).timestamp())


def post(handle, pid, days_ago, text="Buy $TCS for a swing, bullish setup", **kw):
    return {"handle": handle, "post_id": str(pid), "posted_at": session_ts(days_ago), "text": text, "url": f"https://x.com/{handle}/status/{pid}"} | kw


def test_capture_scores_calls_and_shows_them_in_the_feed(client, db):
    r = client.post("/swing/ingest", json={"source": "extension", "items": [post("alice", 1, 40), post("alice", 2, 30, "Short $PAYTM, bearish breakdown"), post("bob", 3, 20, "Good morning")]})
    assert r.status_code == 200
    j = r.json()
    assert j["new"] == 3 and j["calls"] == 2 and j["scored"] == 2 and j["by_kind"] == {"call": 2, "other": 1}
    feed = client.get("/swing/feed").json()
    assert {f["symbol"] for f in feed} == {"TCS", "PAYTM"}
    f = next(x for x in feed if x["symbol"] == "TCS")
    assert f["status"] == "ok" and f["entry_px"] and f["last_close"] and f["pnl"] is not None and f["author"] == "alice" and f["direction"] == "bull"
    assert f["sessions"] > 5 and f["retrospective"] is True
    assert client.get("/swing/feed?symbol=paytm").json()[0]["symbol"] == "PAYTM"
    assert client.get("/swing/feed?scored_only=true&author=@alice").json()


def test_posts_captured_late_are_marked_retrospective_and_live_ones_are_not(client, db):
    live = post("al", 10, 0, "Buy $TCS swing bullish")
    live["posted_at"] = NOW - 600
    old = post("al", 11, 60, "Buy $INFY swing bullish")
    r = client.post("/swing/ingest", json={"items": [live, old]}).json()
    assert r["retrospective"] == 1
    flags = {f["symbol"]: f["retrospective"] for f in client.get("/swing/feed").json()}
    assert flags == {"TCS": False, "INFY": True}


def test_paste_csv_and_validation_and_secret(client, db, monkeypatch):
    csv = f"handle,posted_at,text\n@carol,{session_ts(25)},\"Buy $SBIN swing bullish\"\n"
    assert client.post("/swing/ingest", json={"source": "csv", "text": csv}).json()["new"] == 1
    assert client.post("/swing/ingest", json={"source": "nope", "items": []}).status_code == 422
    bad = client.post("/swing/ingest", json={"items": [{"handle": "", "text": "x"}]}).json()
    assert bad["invalid"] == 1 and bad["new"] == 0
    from app.api import routes_swing
    monkeypatch.setattr(routes_swing, "get_settings", lambda: type("S", (), {"swing_ingest_token": "s3cret"})())
    assert client.post("/swing/ingest", json={"items": [post("dan", 77, 5)]}).status_code == 401
    assert client.post("/swing/ingest", json={"items": [post("dan", 77, 5)]}, headers={"X-QL-Token": "s3cret"}).status_code == 200


def test_overview_leaderboard_is_honest_about_small_samples(client, db):
    items = [post("alice", i, 50 - i, f"Buy ${'TCS' if i % 2 else 'INFY'} swing, bullish") for i in range(1, 9)]
    client.post("/swing/ingest", json={"items": items})
    o = client.get("/swing/overview").json()
    assert o["counts"]["authors"] == 1 and o["counts"]["calls"] >= 6 and o["min_events"] == 30
    lb = o["leaderboard"]
    assert lb[0]["author"] == "alice" and lb[0]["verdict"] == "insufficient sample" and lb[0]["events"] < 30
    assert "overall" in o and "crowd" in o and "by_cap" in o
    assert client.get("/swing/overview?h=7").status_code == 422


def test_author_page_stock_page_and_privacy_controls(client, db):
    client.post("/swing/ingest", json={"items": [post("alice", i, 60 - i * 3, "Buy $TCS swing, bullish") for i in range(1, 8)] + [post("bob", 99, 12, "Buy $INFY swing, bullish")]})
    a = client.get("/swing/author/alice").json()
    assert a["handle"] == "alice" and a["posts"] == 7 and a["kinds"] == {"call": 7} and len(a["calls"]) == 7 and "report" in a
    assert client.get("/swing/author/nobody").status_code == 404
    s = client.get("/swing/stock/TCS").json()
    assert s["authors"] == 1 and len(s["mentions"]) == 7 and s["n_scored"] >= 1
    client.patch("/swing/author/alice", json={"tracked": False})
    assert {r["author"] for r in client.get("/swing/overview").json()["leaderboard"]} == {"bob"}
    d = client.delete("/swing/author/alice").json()
    assert d["posts"] == 7 and d["calls"] == 7
    assert client.get("/swing/author/alice").status_code == 404 and not client.get("/swing/stock/TCS").json()["mentions"]


def test_reposts_do_not_make_an_account_tracked(client, db):
    client.post("/swing/ingest", json={"items": [post("origin", 5, 20, "Buy $TCS swing bullish", is_repost=True), post("friend", 6, 20, "Buy $INFY swing bullish")]})
    lb = {r["author"] for r in client.get("/swing/overview").json()["leaderboard"]}
    assert lb == {"friend"}


def test_recompute_rebuilds_calls_and_outcomes(client, db):
    client.post("/swing/ingest", json={"items": [post("alice", 1, 30, "Buy $TCS swing bullish")]})
    r = client.post("/swing/recompute?full=true").json()
    assert r["scored"] >= 1 and len(client.get("/swing/feed").json()) == 1


def test_mentions_of_my_stocks_and_assistant_tool(client, db):
    from app.agent import tools as tl
    from app.data.models import WatchlistItem
    live = post("alice", 1, 0, "Buy $TCS swing bullish")
    live["posted_at"] = NOW - 3600
    client.post("/swing/ingest", json={"items": [live, post("alice", 2, 0, "Buy $INFY swing bullish") | {"posted_at": NOW - 7200}]})
    db.add(WatchlistItem(symbol="TCS", added_at=1))
    db.commit()
    m = client.get("/swing/mine").json()
    assert m["count"] == 1 and m["mentions"][0]["symbol"] == "TCS" and m["owned_count"] == 0
    t = tl.call(db, "swing_mentions", {})
    assert t["count"] == 1 and "not advice" in t["note"]
    s = tl.call(db, "swing_mentions", {"symbol": "tcs"})
    assert s["authors"] == 1 and "swing_mentions" in tl.TOOLS
    from app.llm.tasks.assistant import briefing_pack
    assert briefing_pack(db)["facts"]["swing.calls_on_my_stocks_7d"] == 1
