"""News impact: classification, exposure map, scoring, fetching and the API."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.data import db as dbmod
from app.main import app
from app.pulse import engine as eng

CFG = eng.load_config()


def test_config_is_consistent():
    tags = set(CFG.tags)
    for d in CFG.drivers.values():
        assert set(d.effects) <= tags, d.id
        if d.kind == "variable":
            assert d.up and d.down, d.id
    for sec, t in CFG.sectors.items():
        assert set(t) <= tags, sec
    for sym, t in CFG.stocks.items():
        assert set(t) <= tags, sym


def ids(title, s=0.0):
    return {h["id"]: h["dir"] for h in eng.classify(title, s, CFG)}


def test_events_follow_the_tone_and_variables_follow_the_words():
    assert ids("India, US close in on trade deal to cut tariffs", 0.6)["india_us_trade"] == 1
    assert ids("Trump threatens fresh tariffs on India", -0.7)["india_us_trade"] == -1
    assert "india_us_trade" not in ids("India US trade talks continue", 0.0)             # no tone: say nothing
    assert ids("Crude oil surges past $90 as OPEC cuts output")["crude_oil"] == 1
    assert ids("Brent falls to two-month low")["crude_oil"] == -1
    assert "crude_oil" not in ids("Crude oil rises and falls in choppy trade")              # unclear direction
    assert ids("Rupee slumps to record low against dollar")["usd_inr"] == 1                 # dollar dearer
    assert ids("RBI cuts repo rate by 25 bps")["rbi_rates"] == -1
    assert ids("RBI hikes repo rate")["rbi_rates"] == 1


def test_company_exposures_default_by_sector_with_overrides():
    t = eng.stock_tags("TCS", "IT", CFG)
    assert t["us_it"] == 1.0 and t["us_revenue"] == 0.9
    assert eng.stock_tags("ONGC", "Energy", CFG)["crude_producer"] == 1.0
    assert eng.stock_tags("IOC", "Energy", CFG).get("crude_producer") is None             # override to zero removes it
    assert eng.stock_tags("NOSUCH", "", CFG) == {}


@pytest.fixture
def db():
    dbmod.init_engine("sqlite:///:memory:")
    return next(dbmod.get_session())


def seed(db, rows):
    import json

    from app.data.models import MarketNews
    now = int(time.time())
    for i, (title, hits, age_h) in enumerate(rows):
        db.add(MarketNews(url_hash=f"h{i}", title=title, url=f"https://x/{i}", source="t", published_at=now - age_h * 3600, fetched_at=now, sentiment=0.5, hits=json.dumps(hits)))
    db.commit()


def test_us_deal_helps_us_earners_and_hurts_nobody_else_unfairly(db):
    seed(db, [("India US trade deal signed", [{"id": "india_us_trade", "dir": 1, "strength": 0.8}], 2)])
    out = eng.impact(db, 3)
    by = {s["symbol"]: s for s in out["stocks"]}
    assert by["TCS"]["score"] > 0.3 and by["TCS"]["label"] == "may benefit"
    assert by["TCS"]["why"][0]["driver"] == "india_us_trade" and "US" in by["TCS"]["why"][0]["because"]
    assert "ONGC" not in by or abs(by["ONGC"]["score"]) < 0.12
    assert out["drivers"][0]["id"] == "india_us_trade" and out["drivers"][0]["read"] == "good news"


def test_crude_up_hurts_airlines_and_helps_producers_and_old_news_fades(db):
    seed(db, [("Crude surges", [{"id": "crude_oil", "dir": 1, "strength": 0.6}], 1)])
    by = {s["symbol"]: s for s in eng.impact(db, 3)["stocks"]}
    assert by["ONGC"]["score"] > 0.2
    fresh = by["INDIGO"]["score"] if "INDIGO" in by else None
    if fresh is not None:
        assert fresh < -0.2
    # the same headline three days old counts for much less
    assert eng.decay(72 * 3600) < 0.3 * eng.decay(3600)


def test_conflicting_news_cancels_out(db):
    seed(db, [("Crude surges", [{"id": "crude_oil", "dir": 1, "strength": 0.6}], 1), ("Crude falls", [{"id": "crude_oil", "dir": -1, "strength": 0.6}], 1)])
    out = eng.impact(db, 3)
    assert out["stocks"] == [] and out["drivers"][0]["read"] == "mixed"


RSS = b"""<rss><channel><item><title>India US trade deal boosts IT stocks - Mint</title><link>https://a/1</link><pubDate>Mon, 14 Dec 2026 05:00:00 GMT</pubDate><source>Mint</source></item>
<item><title>Rupee slumps to record low - ET</title><link>https://a/2</link><pubDate>Mon, 14 Dec 2026 06:00:00 GMT</pubDate><source>ET</source></item></channel></rss>"""


async def test_refresh_reads_every_query_stores_once_and_survives_a_failing_query(db):
    calls = []

    async def get(url):
        calls.append(url)
        if len(calls) == 2:
            raise OSError("down")
        return RSS
    r = await eng.refresh(db, 3, get=get, pause=0)
    assert r["queries"] == len(calls) == len(CFG.drivers) + len(eng.BROAD_QUERIES) and r["errors"] == 1 and r["new"] == 2
    again = await eng.refresh(db, 3, get=get, pause=0)
    assert again["new"] == 0                                                             # same links are not stored twice


@pytest.fixture
def client(tmp_path):
    dbmod.init_engine(f"sqlite:///{tmp_path / 'p.db'}")
    return TestClient(app)


def test_api_marks_my_stocks_and_refresh_is_throttled(client):
    s = next(dbmod.get_session())
    seed(s, [("India US trade deal signed", [{"id": "india_us_trade", "dir": 1, "strength": 0.8}], 2)])
    s.close()
    client.post("/portfolio/transactions", json={"symbol": "TCS", "side": "buy", "qty": 1, "price": 10, "date": "2025-01-01"})
    p = client.get("/pulse").json()
    assert any(x["symbol"] == "TCS" and x["owned"] for x in p["mine"]) and "TCS" in [m["symbol"] for m in p["mine"]]
    assert client.get("/pulse/stock/TCS").json()["tags"][0]["tag"] in {"us_it", "us_revenue"}
    assert client.post("/pulse/refresh").json().get("skipped") is True


def test_every_nse_company_can_be_placed_in_a_sector_from_its_name():
    assert eng.sector_of("X", "Alpha Pharmaceuticals Limited", "", CFG) == "Pharma"
    assert eng.sector_of("X", "Beta Software Technologies Ltd", "", CFG) == "IT"
    assert eng.sector_of("X", "Gamma Steel and Alloys", "", CFG) == "Metals"
    assert eng.sector_of("X", "Delta Life Insurance Company", "", CFG) == "Insurance"
    assert eng.sector_of("X", "Epsilon Bank", "", CFG) == "Banks"
    assert eng.sector_of("X", "Zeta Thing", "", CFG) == ""
    assert eng.sector_of("X", "Whatever", "Technology", CFG) == "IT"                      # a Yahoo sector name is translated
    assert eng.sector_of("X", "Whatever Pharma", "Banks", CFG) == "Banks"                 # a known sector wins over the name
    cands = eng.candidates(CFG)
    assert len(cands) > 700                                                                # far more than the ~90 hand-listed companies


async def test_scoring_reaches_companies_outside_the_curated_lists(db):
    from app.search import universe
    unlisted = next(e for e in universe() if not e.featured and eng.sector_of(e.symbol, e.name, e.sector, CFG) == "IT")
    seed(db, [("India US trade deal signed", [{"id": "india_us_trade", "dir": 1, "strength": 0.8}], 2)])
    out = eng.impact(db, 3)
    row = next(s for s in out["stocks"] if s["symbol"] == unlisted.symbol)
    assert row["score"] > 0.2
    assert out["drivers"][0]["exposed"] and out["drivers"][0]["exposed_total"] > 50


async def test_live_search_finds_new_companies_in_the_affected_sectors(db):
    seed(db, [("India US trade deal signed", [{"id": "india_us_trade", "dir": 1, "strength": 0.8}], 2)])
    asked = []

    async def fake_search(term):
        asked.append(term)
        return [{"symbol": "NEWTECH", "name": "Newtech Systems Limited", "sector": "Technology", "exchange": "NSE", "source": "live"},
                {"symbol": "TCS", "name": "Tata Consultancy", "sector": "Technology", "exchange": "NSE", "source": "live"}]
    d = eng.impact(db, 3)["drivers"]
    assert "IT" in eng.affected_sectors(d, CFG)
    r = await eng.discover(db, d, CFG, fake_search)
    assert r["added"] == 1 and any("software" in t or "IT" in t for t in asked)             # NEWTECH is new, TCS was already known
    by = {s["symbol"]: s for s in eng.impact(db, 3)["stocks"]}
    assert by["NEWTECH"]["score"] > 0.2


def test_search_endpoint_scores_a_typed_company_and_lists_a_sector(client):
    s = next(dbmod.get_session())
    seed(s, [("India US trade deal signed", [{"id": "india_us_trade", "dir": 1, "strength": 0.8}], 2)])
    s.close()
    r = client.get("/pulse/search?q=infosys").json()
    assert r["results"][0]["symbol"] == "INFY" and r["results"][0]["scored"] and r["results"][0]["stock"]["score"] > 0.2
    p = client.get("/pulse/search?q=IT").json()
    assert p["sector"] == "IT" and len(p["sector_peers"]) > 5
