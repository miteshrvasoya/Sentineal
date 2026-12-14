"""Today screen, setup check and refresh-everything."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app import today as td
from app.data import db as dbmod
from app.main import app


@pytest.fixture
def client(tmp_path):
    dbmod.init_engine(f"sqlite:///{tmp_path / 't.db'}")
    return TestClient(app)


def test_empty_install_tells_a_newcomer_what_to_do_first(client):
    t = client.get("/today").json()
    assert t["empty"] and "Welcome" in t["headline"]
    assert t["steps"][0]["title"] == "Add what you own"
    assert any("setup" in s["title"].lower() for s in t["steps"])               # nothing is set up yet


def test_setup_check_explains_each_problem_with_a_fix(client):
    c = client.get("/setup/check").json()
    by = {r["id"]: r for r in c["checks"]}
    assert by["db"]["status"] == "ok" and by["prices"]["status"] == "fail" and by["prices"]["fix"]
    assert by["scheduler"]["status"] == "warn" and "SCHEDULER_ENABLED" in by["scheduler"]["fix"]       # tests run with it off
    assert by["ai"]["optional"] and by["angel"]["optional"] and by["extension"]["optional"]
    assert c["problems"] >= 2 and c["ready"] is False and c["first_problem"]


def test_extension_check_in_is_recorded(client, tmp_path, monkeypatch):
    from app.swing import collector as col
    monkeypatch.setattr(col, "STATE", tmp_path / "state.json")
    s = next(dbmod.get_session())
    col.browser_next(s)
    by = {r["id"]: r for r in td.setup_check(s)["checks"]}
    assert by["extension"]["status"] == "ok"


def test_today_with_holdings_shows_money_news_and_ipos(client):
    from app.data.models import Ipo, MarketNews
    s = next(dbmod.get_session())
    import json
    s.add(MarketNews(url_hash="a", title="India US trade deal", url="https://x", source="t", published_at=int(time.time()) - 3600, fetched_at=int(time.time()), sentiment=0.5,
                     hits=json.dumps([{"id": "india_us_trade", "dir": 1, "strength": 0.8}])))
    from datetime import timedelta

    from app.ipo.service import today_ist
    d = today_ist()
    s.add(Ipo(key="acme", name="Acme Ltd", segment="mainboard", open_date=(d - timedelta(days=1)).isoformat(), close_date=(d + timedelta(days=2)).isoformat(), sources="[]"))
    s.commit()
    s.close()
    client.post("/portfolio/transactions", json={"symbol": "TCS", "side": "buy", "qty": 2, "price": 100, "date": "2025-01-01"})
    t = client.get("/today").json()
    assert not t["empty"] and "worth" in t["headline"]
    assert any(n["symbol"] == "TCS" and n["owned"] for n in t["news"])
    assert t["ipos"] and t["ipos"][0]["name"] == "Acme Ltd"
    assert any("News may affect" in x["title"] for x in t["steps"]) and any("IPO" in x["title"] for x in t["steps"])
    assert t["fresh"]["stale"] is True


async def test_refresh_all_keeps_going_when_one_part_fails(client, monkeypatch):
    from app.pulse import engine as eng

    async def boom(*a, **k):
        raise RuntimeError("down")
    monkeypatch.setattr(eng, "refresh", boom)
    s = next(dbmod.get_session())
    seen = []
    out = await td.refresh_all(s, lambda x, m: seen.append(m))
    assert out["news"]["error"] == "down" and "ipo" in out and "prices" in out
    assert seen[0].startswith("Updating prices") and any("IPO" in m for m in seen)
