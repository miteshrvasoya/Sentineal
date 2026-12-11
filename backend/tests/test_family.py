"""Family portfolio: members, per-person records, combined view, per-member Angel One keys, and upgrading an old SQLite file."""
from __future__ import annotations

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import members as mb
from app import portfolio as pf
from app.data import db as dbmod
from app.data.models import BrokerHolding, PortfolioTxn
from app.main import app


@pytest.fixture
def client(tmp_path):
    dbmod.init_engine(f"sqlite:///{tmp_path / 't.db'}")
    return TestClient(app)


def buy(client, sym, qty, price, date, member=1):
    r = client.post("/portfolio/transactions", json={"symbol": sym, "side": "buy", "qty": qty, "price": price, "date": date, "member_id": member})
    assert r.status_code == 201, r.text


def test_members_default_add_rename_and_guards(client):
    ms = client.get("/members").json()
    assert [m["name"] for m in ms] == ["Me"]
    a = client.post("/members", json={"name": "Dad", "env_key": "dad!"}).json()
    assert a["env_key"] == "DAD"
    assert client.post("/members", json={"name": "dad"}).status_code == 409
    assert client.post("/members", json={"name": "Mum", "env_key": "DAD"}).status_code == 409
    assert client.delete("/members/1").status_code == 409
    assert client.patch(f"/members/{a['id']}", json={"name": "Papa", "env_key": "DAD"}).json()["name"] == "Papa"
    assert client.post("/portfolio/transactions", json={"symbol": "TCS", "side": "buy", "qty": 1, "price": 10, "date": "2025-01-01", "member_id": 99}).status_code == 422


def test_each_person_has_their_own_shares_and_everyone_adds_up(client):
    dad = client.post("/members", json={"name": "Dad"}).json()["id"]
    buy(client, "TCS", 10, 3000, "2025-01-10")
    buy(client, "TCS", 5, 3200, "2025-02-10", dad)
    buy(client, "INFY", 20, 1500, "2025-02-11", dad)
    # Dad cannot sell the shares that belong to me
    r = client.post("/portfolio/transactions", json={"symbol": "TCS", "side": "sell", "qty": 12, "price": 3300, "date": "2025-03-01", "member_id": dad})
    assert r.status_code == 422
    # ...but I can sell my own
    assert client.post("/portfolio/transactions", json={"symbol": "TCS", "side": "sell", "qty": 4, "price": 3300, "date": "2025-03-01", "member_id": 1}).status_code == 201
    s = pf.summarize(next(dbmod.get_session()))
    tcs = next(p for p in s["positions"] if p["symbol"] == "TCS")
    assert tcs["qty"] == 11 and {h["member"]: h["qty"] for h in tcs["holders"]} == {"Me": 6, "Dad": 5}
    me = client.get("/portfolio?member=1").json()
    assert [p["symbol"] for p in me["positions"]] == ["TCS"] and me["positions"][0]["qty"] == 6 and me["viewing"]["name"] == "Me"
    papa = client.get(f"/portfolio?member={dad}").json()
    assert {p["symbol"]: p["qty"] for p in papa["positions"]} == {"TCS": 5, "INFY": 20}
    allp = client.get("/portfolio").json()
    assert allp["viewing"]["name"] == "Everyone" and len(allp["members"]) == 2 and allp["summary"]["holdings"] == 2
    assert len(client.get("/portfolio/transactions").json()) == 4 and len(client.get(f"/portfolio/transactions?member={dad}").json()) == 2
    assert client.get("/portfolio?member=42").status_code == 404


def test_removing_a_person_needs_confirmation_and_deletes_their_records(client):
    dad = client.post("/members", json={"name": "Dad"}).json()["id"]
    buy(client, "TCS", 5, 3200, "2025-02-10", dad)
    assert client.delete(f"/members/{dad}").status_code == 409
    assert client.delete(f"/members/{dad}?confirm=true").json()["trades_deleted"] == 1
    assert client.get("/portfolio").json()["empty"] is True


def test_broker_snapshots_are_kept_per_person(client):
    from app import broker
    s = next(dbmod.get_session())
    mb.ensure_default(s)
    dad = client.post("/members", json={"name": "Dad"}).json()["id"]
    broker.store(s, [{"symbol": "TCS", "exchange": "NSE", "isin": "", "qty": 3, "avg_price": 100, "ltp": 110}], 1)
    broker.store(s, [{"symbol": "TCS", "exchange": "NSE", "isin": "", "qty": 7, "avg_price": 200, "ltp": 210}], dad)
    broker.store(s, [{"symbol": "TCS", "exchange": "NSE", "isin": "", "qty": 4, "avg_price": 100, "ltp": 110}], 1)      # a re-sync only replaces that person's rows
    rows = {(b.member_id, b.symbol): b.qty for b in s.query(BrokerHolding)}
    assert rows == {(1, "TCS"): 4, (dad, "TCS"): 7}
    both = pf.summarize(s)
    p = both["positions"][0]
    assert p["qty"] == 11 and abs(p["avg_cost"] - (4 * 100 + 7 * 200) / 11) < 1e-9 and {h["member"] for h in p["holders"]} == {"Me", "Dad"}
    assert pf.summarize(s, dad)["positions"][0]["qty"] == 7
    assert pf.holding_symbols(s) == ["TCS"]


def test_per_member_angel_keys_come_from_env_only(monkeypatch):
    monkeypatch.setenv("ANGEL_DAD_API_KEY", "k")
    monkeypatch.setenv("ANGEL_DAD_CLIENT_CODE", "c")
    monkeypatch.setenv("ANGEL_DAD_PIN", "1234")
    assert mb.env_creds("DAD") == {"api_key": "k", "client": "c", "pin": "1234", "totp": ""}
    monkeypatch.setenv("ANGEL_DAD_TOTP_SECRET", "ABC")
    assert all(mb.env_creds("DAD").values())
    assert mb.clean_key("my dad-2") == "MYDAD2"


def test_old_sqlite_file_is_upgraded_without_losing_rows(tmp_path):
    f = tmp_path / "old.db"
    con = sqlite3.connect(f)
    con.executescript("""
        CREATE TABLE portfolio_txns (id INTEGER PRIMARY KEY AUTOINCREMENT, symbol VARCHAR(32), side VARCHAR(4), qty FLOAT, price FLOAT, fees FLOAT, date VARCHAR(10), note TEXT, created BIGINT);
        INSERT INTO portfolio_txns (symbol, side, qty, price, fees, date, note, created) VALUES ('TCS','buy',2,100,0,'2025-01-01','',0);
        CREATE TABLE broker_holdings (source VARCHAR(16), symbol VARCHAR(32), exchange VARCHAR(8), isin VARCHAR(16), qty FLOAT, avg_price FLOAT, ltp FLOAT, synced_at BIGINT, PRIMARY KEY (source, symbol));
        INSERT INTO broker_holdings VALUES ('angelone','INFY','NSE','',5,10,11,0);
        CREATE TABLE jobs (id VARCHAR(40) PRIMARY KEY, kind VARCHAR(20), symbol VARCHAR(32), status VARCHAR(10), progress FLOAT, created BIGINT);
    """)
    con.commit()
    con.close()
    dbmod.init_engine(f"sqlite:///{f}")
    s = next(dbmod.get_session())
    t = s.query(PortfolioTxn).one()
    assert (t.symbol, t.member_id) == ("TCS", 1)
    b = s.query(BrokerHolding).one()
    assert (b.symbol, b.member_id, b.qty) == ("INFY", 1, 5)
    s2 = pf.summarize(s)
    assert {p["symbol"] for p in s2["positions"]} == {"TCS", "INFY"}
