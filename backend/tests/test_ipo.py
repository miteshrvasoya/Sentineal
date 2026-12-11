"""IPO module: page parsing, merging sources, GMP / post / news extraction, listing-gain facts, the cross-IPO study, API and the shared X collector."""
import json
import time
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from app.data import calendar as cal
from app.data import db as dbmod
from app.data.models import Ipo, IpoGmp, IpoPost
from app.data.prices import upsert_prices
from app.ipo import analysis as an
from app.ipo import news as nw
from app.ipo import parse as P
from app.ipo import posts as po
from app.ipo import service as svc
from app.ipo import sources as src
from app.swing import collector as col

TODAY = date(2026, 3, 4)

LIST_HTML = """<html><body><table><tr><th>Issuer Company</th><th>Opening Date</th><th>Closing Date</th><th>Listing Date</th><th>Issue Price (Rs)</th><th>Total Issue Amount (Rs.cr.)</th><th>Listing at</th></tr>
<tr><td>Alpha Foods Ltd. IPO</td><td>Jan 6, 2026</td><td>Jan 8, 2026</td><td>Jan 13, 2026</td><td>₹ 95 to ₹ 100</td><td>1,250.5</td><td>118</td></tr>
<tr><td>Beta Energy Limited (SME)</td><td>Mar 5, 2026</td><td>Mar 9, 2026</td><td></td><td>60</td><td>45</td><td>--</td></tr>
<tr><td></td><td>x</td></tr></table></body></html>"""
GMP_HTML = """<table><tr><th>IPO Name</th><th>Price Band</th><th>GMP (₹)</th><th>Open</th><th>Close</th></tr>
<tr><td>Beta Energy IPO</td><td>₹58 - ₹60</td><td>₹ 12 (20%)</td><td>05-Mar-2026</td><td>09-Mar-2026</td></tr>
<tr><td>Gamma Retail Ltd</td><td>₹300</td><td>--</td><td>10-Mar-2026</td><td>12-Mar-2026</td></tr></table>"""


async def fake_fetch(url, render=False):
    return GMP_HTML if "gmp" in url else LIST_HTML


@pytest.fixture
def db():
    dbmod.init_engine("sqlite:///:memory:")
    return next(dbmod.get_session())


# ---------- parsing ----------
def test_dates_numbers_and_names_in_many_layouts():
    assert P.parse_date("Jan 5, 2025") == "2025-01-05" and P.parse_date("05-Jan-25") == "2025-01-05"
    assert P.parse_date("5th Feb 2026") == "2026-02-05" and P.parse_date("05/01/2025") == "2025-01-05"
    assert P.parse_date("Feb 9", 2026) == "2026-02-09" and P.parse_date("Feb 9") is None and P.parse_date("soon") is None
    assert P.num("₹ 1,245.50") == 1245.5 and P.num("45 (12.3%)") == 45 and P.num("-5") == -5 and P.num("--") is None and P.num("−7") == -7
    assert P.price_band("₹ 95 to ₹ 100") == (95, 100) and P.price_band("60") == (60, 60) and P.price_band("") == (None, None)
    assert P.norm_name("Ola Electric Mobility Ltd. IPO (SME)") == "ola electric mobility"
    assert P.same_company("beta energy", "beta energy") and not P.same_company("alpha foods", "beta energy")


def test_tables_are_found_by_header_words_not_position():
    rows = src.list_rows(LIST_HTML, TODAY)
    assert [r["name"] for r in rows] == ["Alpha Foods Ltd. IPO", "Beta Energy Limited (SME)"]
    a, b = rows
    assert (a["open"], a["close"], a["listing_date"], a["price_lo"], a["price_hi"], a["size_cr"], a["listing_price"]) == ("2026-01-06", "2026-01-08", "2026-01-13", 95, 100, 1250.5, 118)
    assert b["segment"] == "sme" and b["listing_date"] is None and b["listing_price"] is None
    g = src.gmp_rows(GMP_HTML, TODAY)
    assert len(g) == 1 and g[0]["gmp"] == 12 and g[0]["price_hi"] == 60 and g[0]["open"] == "2026-03-05"       # '--' GMP rows are skipped
    assert src.list_rows("<p>nothing here</p>") == [] and src.list_rows("<table><tr><td>broken") == []


def test_year_placeholder_expands_to_history():
    assert src.expand("https://x/y?year={year}", date(2026, 3, 4)) == ["https://x/y?year=2026", "https://x/y?year=2025", "https://x/y?year=2024"]
    assert src.expand("https://x/y") == ["https://x/y"]


async def test_a_failing_or_changed_site_is_reported_not_fatal(monkeypatch):
    monkeypatch.setattr(src, "load_config", lambda: [{"name": "dead", "kind": "list", "url": "http://a"}, {"name": "empty", "kind": "list", "url": "http://b", "render_fallback": False},
                                                        {"name": "ok", "kind": "list", "url": "http://c"}])

    async def f(url, render=False):
        if "a" in url.split("//")[1]:
            raise RuntimeError("HTTP 503")
        return "<p>layout changed</p>" if "b" in url.split("//")[1] else LIST_HTML
    out = await src.pull("list", f, TODAY)
    rep = {r["source"]: r for r in out["report"]}
    assert not rep["dead"]["ok"] and "503" in rep["dead"]["error"]
    assert not rep["empty"]["ok"] and "layout" in rep["empty"]["error"]
    assert rep["ok"]["ok"] and rep["ok"]["rows"] == 2 and len(out["rows"]) == 2


# ---------- merging & status ----------
async def test_sources_merge_into_one_ipo_and_gmp_keeps_one_reading_per_day(db, monkeypatch):
    monkeypatch.setattr(src, "load_config", lambda: [{"name": "L", "kind": "list", "url": "http://l"}, {"name": "G", "kind": "gmp", "url": "http://gmp"}])
    a = await svc.sync_lists(db, fake_fetch, TODAY)
    assert a["new"] == 2
    b = await svc.sync_gmp(db, fake_fetch, TODAY)
    assert b["new_ipos"] == 0 and b["readings"] == 1                                  # Beta matched across 'Beta Energy Limited (SME)' vs 'Beta Energy IPO'; Gamma has no GMP yet and is skipped
    assert db.query(Ipo).count() == 2 and db.query(IpoGmp).count() == 1
    await svc.sync_gmp(db, fake_fetch, TODAY)
    assert db.query(IpoGmp).count() == 1                                             # same day, same source: updated, not duplicated
    beta = db.query(Ipo).filter(Ipo.key == "beta energy").one()
    assert json.loads(beta.sources) == ["G", "L"] and beta.price_hi == 60 and beta.segment == "sme"


def test_status_follows_the_dates(db):
    i = Ipo(key="k", name="K", open_date="2026-03-05", close_date="2026-03-09", listing_date="2026-03-12", sources="[]")
    st = lambda d: svc.status_of(i, date.fromisoformat(d))  # noqa: E731
    assert [st("2026-03-04"), st("2026-03-05"), st("2026-03-09"), st("2026-03-10"), st("2026-03-12")] == ["upcoming", "open", "open", "closed", "listed"]
    j = Ipo(key="j", name="J", open_date="2026-01-05", close_date="2026-01-08", sources="[]")
    assert svc.status_of(j, date(2026, 1, 10)) == "closed" and svc.status_of(j, date(2026, 2, 10)) == "listed"


def test_symbol_is_matched_from_the_nse_list_only_when_unambiguous():
    assert svc.resolve_symbol(P.norm_name("Tata Consultancy Services Limited")) == "TCS"
    assert svc.resolve_symbol("zzzz not a company") is None


# ---------- posts ----------
def test_post_matching_needs_the_name_and_an_ipo_word_and_understands_hashtags():
    assert po.matches("Ola Electric IPO GMP today", "ola electric mobility")           # the short name is enough ('mobility' is a generic word)
    assert po.matches("Alpha Foods IPO: subscribed 12x on day 2", "alpha foods")
    assert po.matches("#AlphaFoodsIPO GMP rising", "alpha foods")
    assert not po.matches("I love alpha foods for lunch", "alpha foods")             # name without an IPO word
    assert not po.matches("Gamma IPO is open", "alpha foods")
    assert po.aliases("sagility technologies") == ["sagility technologies", "sagility"] and po.aliases("zeta technologies") == ["zeta technologies"]     # short names are never used alone


@pytest.mark.parametrize("text,price,want", [
    ("Alpha IPO GMP ₹45 today", 100, 45), ("GMP: 45 rs", 100, 45), ("GMP Rs. -10", 100, -10), ("₹30 GMP now", 100, 30), ("GMP 12%", 100, 12),
    ("GMP 12%", None, None), ("GMP 2024 report", 100, None), ("no premium info", 100, None), ("GMP is Rs 450 per share", 100, None), ("GMP is Rs 250", None, 250)])
def test_gmp_is_read_from_posts_with_sanity_checks(text, price, want):
    assert po.extract_gmp(text, price) == want


def seed_ipo(db, name="Alpha Foods Limited", **kw):
    d = dict(key=P.norm_name(name), name=name, segment="mainboard", open_date="2026-01-06", close_date="2026-01-08", listing_date="2026-01-13", price_lo=95, price_hi=100, sources="[]")
    d.update(kw)
    i = Ipo(**d)
    db.add(i)
    db.commit()
    return i


def ts(day, hh=10):
    y, m, d = map(int, day.split("-"))
    return int(datetime(y, m, d, hh, 0, tzinfo=cal.IST).timestamp())


def test_ingest_stores_only_ipo_posts_dedupes_and_records_stated_gmp(db):
    a = seed_ipo(db)
    seed_ipo(db, "Beta Energy Limited", open_date="2026-02-01", close_date="2026-02-04", listing_date="2026-02-09")
    items = [{"handle": "r1", "post_id": "1", "posted_at": ts("2026-01-07"), "text": "Alpha Foods IPO GMP ₹30, subscribed 5x, great!"},
             {"handle": "r2", "post_id": "2", "posted_at": ts("2026-01-07"), "text": "Nifty closes flat today"},
             {"handle": "r3", "post_id": "3", "posted_at": ts("2026-01-07"), "text": "RT Alpha Foods IPO", "is_repost": True},
             {"handle": "bad handle!", "post_id": "4", "posted_at": ts("2026-01-07"), "text": "Alpha Foods IPO"}]
    r = po.ingest(db, items, "paste", now=ts("2026-01-08"))
    assert r["new"] == 1 and r["not_about_an_ipo"] == 2 and r["invalid"] == 1
    assert po.ingest(db, items[:1], "paste", now=ts("2026-01-08"))["duplicate"] == 1
    p = db.query(IpoPost).one()
    assert p.ipo_id == a.id and p.gmp == 30 and p.sentiment > 0
    h = po.ingest(db, [{"handle": "x", "post_id": "9", "posted_at": ts("2026-02-01"), "text": "Beta energy lots of GMP talk, apply?"}], "browser", db.query(Ipo).filter(Ipo.key == "beta energy").one().id, ts("2026-02-02"))
    assert h["new"] == 1                                                                 # a search made for that IPO keeps its results


def test_pasted_gmp_history_lines():
    got = po_lines = po.parse_gmp_lines("Alpha Foods, 2026-01-05, 20\nAlpha Foods\t06-Jan-2026\t25\njunk line\nAlpha, bad, 3")
    assert [(g["day"], g["gmp"]) for g in got] == [("2026-01-05", 20), ("2026-01-06", 25)] and po_lines


RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Alpha Foods IPO opens Jan 6: price band, GMP - Mint</title><link>http://n/1</link><pubDate>Mon, 05 Jan 2026 06:00:00 GMT</pubDate><source>Mint</source><description>Alpha Foods raises money</description></item>
<item><title>Unrelated Co IPO news</title><link>http://n/2</link><pubDate>Mon, 05 Jan 2026 06:00:00 GMT</pubDate></item>
<item><title>Alpha Foods shares list at premium</title><link>http://n/3</link><pubDate>Tue, 13 Jan 2026 05:00:00 GMT</pubDate></item></channel></rss>"""


async def test_news_keeps_articles_that_name_the_company_and_does_not_double_store(db):
    i = seed_ipo(db)
    items = nw.parse(RSS, i.key)
    assert [x["title"] for x in items] == ["Alpha Foods IPO opens Jan 6: price band, GMP", "Alpha Foods shares list at premium"]
    assert "after%3A2025-12-07" in nw.query_url(i, *nw.window(i, TODAY))
    n = await svc.fetch_news(db, i, get=lambda url: _coro(RSS))
    assert n == 2 and await svc.fetch_news(db, i, get=lambda url: _coro(RSS)) == 0 and i.news_fetched_at > 0


async def _coro(v):
    return v


# ---------- facts & study ----------
def frame(listing_day, opens_closes, hi_lo=(1.05, 0.95)):
    idx = pd.bdate_range(start=listing_day, periods=len(opens_closes), tz="UTC")
    o = np.array([a for a, _ in opens_closes], float)
    c = np.array([b for _, b in opens_closes], float)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * hi_lo[0], "low": np.minimum(o, c) * hi_lo[1], "close": c, "adj_close": c, "volume": 1e6}, index=idx)


def test_listing_gain_is_open_over_issue_price_and_later_returns_start_at_the_listing_open(db):
    i = seed_ipo(db)
    upsert_prices(db, "ALPHA", "1d", frame("2026-01-13", [(130, 126)] + [(126 + k, 127 + k) for k in range(70)]), "t")
    i.symbol = "ALPHA"
    db.commit()
    r = an.price_facts(i, svc.track(db, i))
    assert r["listing_open"] == 130 and r["listing_gain"] == pytest.approx(0.30) and r["day1_gain"] == pytest.approx(0.26)
    assert r["after_5"] == pytest.approx(131 / 130 - 1) and r["after_20"] == pytest.approx(146 / 130 - 1) and r["after_60"] is not None
    assert r["now_return"] == pytest.approx(r["now"] / 100 - 1) and r["peak_return"] > r["now_return"] > 0 and r["trough_return"] < 0.3 and r["sessions"] == 71


def test_a_website_listing_price_is_used_only_when_there_is_no_price_history(db):
    i = seed_ipo(db, listing_price_site=118)
    r = an.price_facts(i, pd.DataFrame())
    assert r["listing_gain"] == pytest.approx(0.18) and r["listing_source"] == "website" and r["after_20"] is None


def test_gmp_series_combines_sites_posts_and_manual_by_day_median(db):
    i = seed_ipo(db)
    svc.add_gmp(db, i.id, "2026-01-06", 20, "A", "site")
    svc.add_gmp(db, i.id, "2026-01-06", 30, "B", "site")
    svc.add_gmp(db, i.id, "2026-01-07", 40, "manual", "manual")
    db.add(IpoPost(ipo_id=i.id, post_id="p", handle="h", posted_at=ts("2026-01-07"), text="t", gmp=50, sentiment=0.1, source="paste"))
    db.commit()
    g = svc.gmp_series(db, i.id)
    assert [(c["day"], c["gmp"]) for c in g["combined"]] == [("2026-01-06", 25.0), ("2026-01-07", 45.0)]
    assert set(g["sources"]) == {"A", "B", "manual"} and g["posts"][0]["n"] == 1
    f = an.buzz_facts(db, i, g)
    assert f["gmp_final"] == 45 and f["gmp_peak"] == 45 and f["gmp_first"] == 25 and f["gmp_pct"] == pytest.approx(0.45) and f["gmp_trend"] == 20


def test_gmp_after_listing_day_is_ignored_for_the_final_reading(db):
    i = seed_ipo(db)
    svc.add_gmp(db, i.id, "2026-01-10", 10, "A", "site")
    svc.add_gmp(db, i.id, "2026-01-14", 99, "A", "site")                             # listed already: not a prediction any more
    assert an.buzz_facts(db, i, svc.gmp_series(db, i.id))["gmp_final"] == 10


def build_world(db, n=40, seed=3, informative=True):
    """n listed IPOs. When `informative`, GMP and buzz really relate to the listing gain; otherwise they are noise."""
    rng = np.random.default_rng(seed)
    base = date(2025, 4, 1)
    for k in range(n):
        gain = rng.normal(0.12, 0.2)
        d = base + timedelta(days=9 * k)
        d = d + timedelta(days=(7 - d.weekday()) % 7 if d.weekday() >= 5 else 0)
        o, c, l_ = d.isoformat(), (d + timedelta(days=2)).isoformat(), (d + timedelta(days=7)).isoformat()
        i = seed_ipo(db, f"Company{chr(65 + k % 26)}{k} Limited", open_date=o, close_date=c, listing_date=l_, price_lo=100, price_hi=100, symbol=f"CO{k}", sub_total=max(0.5, float(np.exp(1 + 4 * gain + rng.normal(0, 0.3)) if informative else np.exp(rng.normal(2, 1)))))
        listing = 100 * (1 + gain)
        upsert_prices(db, f"CO{k}", "1d", frame(l_, [(listing, listing * 0.99)] + [(listing * (1 + 0.003 * j), listing * (1 + 0.003 * j)) for j in range(1, 70)]), "t")
        g = (gain + rng.normal(0, 0.05) if informative else rng.normal(0.1, 0.2)) * 100
        svc.add_gmp(db, i.id, (date.fromisoformat(l_) - timedelta(days=1)).isoformat(), g, "A", "site")
        nposts = int(max(0, 5 + 40 * gain + rng.normal(0, 3))) if informative else int(rng.integers(0, 40))
        t0 = ts(o)
        for j in range(nposts):
            db.add(IpoPost(ipo_id=i.id, post_id=f"{k}-{j}", handle=f"u{j}", posted_at=t0 + j * 600, text="ipo", sentiment=0.2, source="paste"))
        i.x_searched_at = 1
        i.news_fetched_at = 1
    db.commit()


def test_study_finds_the_relations_that_are_really_there_and_says_so_plainly(db):
    build_world(db, 40, informative=True)
    s = an.study(an.all_rows(db))
    assert s["summary"]["listed"] == 40 and s["summary"]["with_gmp"] == 40 and s["summary"]["with_buzz"] == 40
    g, b, sub = s["correlations"]["gmp"], s["correlations"]["buzz"], s["correlations"]["subscription"]
    assert g["n"] == 40 and g["rho"] > 0.8 and g["ci"][0] > 0.5 and b["rho"] > 0.6 and sub["rho"] > 0.6
    assert "unlikely to be luck alone" in s["sentences"]["gmp"] and "does not mean one causes the other" in s["sentences"]["gmp"]
    assert abs(s["gmp_accuracy"]["mean_error"]) < 0.05 and s["gmp_accuracy"]["direction_hit"] > 0.8
    top = {x["group"]: x for x in s["by_buzz"]}
    assert top["highest third"]["listing_gain"]["mean"] > top["lowest third"]["listing_gain"]["mean"]


def test_study_does_not_invent_a_link_in_noise_and_refuses_small_samples(db):
    flagged = total = 0
    for seed in range(21, 27):                                     # six noise-only worlds: only the odd chance finding (about 5%) may be reported
        dbmod.init_engine("sqlite:///:memory:")
        d = next(dbmod.get_session())
        build_world(d, 30, seed=seed, informative=False)
        s = an.study(an.all_rows(d))
        for k in ("gmp", "buzz", "subscription"):
            total += 1
            flagged += "unlikely to be luck alone" in s["sentences"][k]
    assert flagged <= 3 and total == 18
    dbmod.init_engine("sqlite:///:memory:")
    db = next(dbmod.get_session())
    build_world(db, 40, seed=11, informative=False)
    small = an.study([r for r in an.all_rows(db)][:6])
    assert "Too few IPOs" in small["sentences"]["gmp"] and small["by_buzz"] == []


# ---------- API ----------
def test_api_overview_detail_patch_manual_gmp_and_study(client):
    s = next(dbmod.get_session())
    a = seed_ipo(s)
    b = seed_ipo(s, "Beta Energy Limited", open_date=(svc.today_ist() + timedelta(days=1)).isoformat(), close_date=(svc.today_ist() + timedelta(days=4)).isoformat(), listing_date=None, price_lo=58, price_hi=60)
    upsert_prices(s, "ALPHA", "1d", frame("2026-01-13", [(130, 126)] + [(127, 128)] * 30), "t")
    a.symbol = "ALPHA"
    s.commit()
    ids = (a.id, b.id)
    s.close()
    r = client.get("/ipo/overview?years=5").json()
    assert [x["name"] for x in r["current"]] == ["Beta Energy Limited"] and r["current"][0]["status"] == "upcoming"
    assert [x["name"] for x in r["listed"]] == ["Alpha Foods Limited"] and r["listed"][0]["listing_gain"] == pytest.approx(0.30)
    assert r["coverage"]["listed"] == 1 and r["coverage"]["with_prices"] == 1
    assert client.post("/ipo/gmp", json={"ipo_id": ids[1], "gmp": 14, "day": "2026-03-01"}).json() == {"added": 1}
    assert client.post("/ipo/gmp", json={"text": "Beta Energy, 2026-03-02, 18"}).json() == {"added": 1}
    assert client.post("/ipo/gmp", json={"ipo_id": ids[1]}).status_code == 422
    assert client.post("/ipo/gmp", json={"ipo_id": ids[1], "gmp": 1, "day": "nope"}).status_code == 422
    d = client.get(f"/ipo/{ids[1]}").json()
    assert [c["gmp"] for c in d["gmp"]["combined"]] == [14, 18] and d["ipo"]["issue_price"] == 60 and d["price"] == []
    da = client.get(f"/ipo/{ids[0]}").json()
    assert len(da["price"]) == 31 and da["price"][0]["o"] == 130
    assert client.patch(f"/ipo/{ids[1]}", json={"symbol": " betaen ", "notes": "watching"}).json()["symbol"] == "BETAEN"
    assert client.patch(f"/ipo/{ids[1]}", json={"listing_date": "31-01"}).status_code == 422
    assert client.get("/ipo/9999").status_code == 404
    assert client.get("/ipo/study?segment=sme").json()["summary"]["listed"] == 0
    p = client.post("/ipo/ingest", json={"items": [{"handle": "z", "post_id": "1", "posted_at": ts("2026-01-07"), "text": "Alpha Foods IPO GMP ₹33 looks strong"}]}).json()
    assert p["new"] == 1
    assert client.post("/ipo/ingest", json={"items": [], "ipo_id": 9999}).status_code == 404


def test_ingest_endpoint_honours_the_shared_secret(client, monkeypatch):
    from app.api import routes_ipo
    monkeypatch.setattr(routes_ipo, "get_settings", lambda: type("S", (), {"swing_ingest_token": "s3", "ipo_x_enabled": False})())
    assert client.post("/ipo/ingest", json={"items": []}).status_code == 401
    assert client.post("/ipo/ingest", json={"items": []}, headers={"X-QL-Token": "s3"}).status_code == 200


# ---------- the X collector, reused for IPO searches ----------
@pytest.fixture
def cenv(tmp_path, monkeypatch):
    monkeypatch.setattr(col, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(col, "PROFILE", tmp_path / "profile")
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / ".ql-login").write_text("x")
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": "", "swing_max_posts": 50, "swing_headless": True, "swing_chrome_path": ""})())
    dbmod.init_engine("sqlite:///:memory:")
    return next(dbmod.get_session())


async def test_ipo_searches_use_the_same_login_limits_and_backoff(cenv):
    db = cenv
    i = seed_ipo(db)
    seen = []

    async def good(args):
        seen.append(args)
        return {"ok": True, "posts": [{"handle": "q", "post_id": "7", "posted_at": "2026-01-07T04:30:00Z", "text": "Alpha Foods IPO GMP ₹22"}], "seen": 1}
    now = datetime(2026, 3, 4, 11, 0, tzinfo=cal.IST)
    out = await col.run_collect(db, now, good, url="https://x.com/search?q=a", handler=lambda posts, n: po.ingest(db, posts, "browser", i.id, n), allow_empty=True)
    assert out["ok"] and out["new"] == 1 and "--allow-empty" in seen[0] and "https://x.com/search?q=a" in seen[0]
    # right after, the swing list and IPO searches share ONE budget: too soon for anything
    again = await col.run_collect(db, now + timedelta(minutes=5), good, url="https://x.com/search?q=b", handler=lambda p, n: {}, allow_empty=True)
    assert again["skipped"] and "Too soon" in again["message"]

    async def wall(args):
        return {"ok": False, "blocked": True, "reason": "ratelimit", "posts": []}
    st = await col.run_collect(db, now + timedelta(hours=1), wall, url="https://x.com/search?q=c", handler=lambda p, n: {}, allow_empty=True)
    assert st["blocked"] and st["paused_minutes"] == 30
    paused = await col.run_collect(db, now + timedelta(hours=1, minutes=10), good, url="https://x.com/search?q=d", handler=lambda p, n: {}, force_interval=True)
    assert paused["skipped"] and "Paused" in paused["message"]


def test_next_search_goes_to_open_ipos_first_then_recent_then_history_and_dates_bound_old_searches(db):
    old = seed_ipo(db, "Old Mills Limited", open_date="2025-03-03", close_date="2025-03-05", listing_date="2025-03-10")
    new = seed_ipo(db, "Fresh Labs Limited", open_date=(date.today() - timedelta(days=1)).isoformat(), close_date=(date.today() + timedelta(days=2)).isoformat(), listing_date=None)
    ipo, q = svc.next_x_target(db)
    assert ipo.id == new.id and "since:" not in q and '"Fresh Labs"' in q
    new.x_searched_at = int(time.time())
    ipo, q = svc.next_x_target(db)
    assert ipo.id == old.id and "since:2025-02-17 until:2025-03-12" in q
    old.x_searched_at = 1
    assert svc.next_x_target(db) is None
    assert svc.search_url(q).startswith("https://x.com/search?q=") and "f=live" in svc.search_url(q)


def test_collector_command_for_searches_allows_a_genuinely_empty_result_only_when_asked():
    a = col.command("collect", "https://x.com/search?q=z", 50, True, "", True)
    b = col.command("collect", "https://x.com/search?q=z", 50, True, "")
    assert "--allow-empty" in a and "--allow-empty" not in b


# ---------- real browser (needs Node + Chrome; skipped otherwise) ----------
def _browser_helpers():
    from tests import test_swing_collector as t
    return t


async def test_a_search_with_truly_no_results_is_ok_only_when_allowed(tmp_path):
    t = _browser_helpers()
    if not (t.shutil.which("node") and t.CHROME and t.NODE_PATH):
        pytest.skip("needs node, playwright and Chrome")
    import os
    import threading
    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    h = partial(SimpleHTTPRequestHandler, directory=str(t.FIX))
    h.log_message = lambda *a, **k: None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    os.environ["NODE_PATH"] = t.NODE_PATH
    try:
        for flag, want_blocked in ((True, False), (False, True)):
            args = col.command("collect", f"{base}/search_empty.html", 50, True, t.CHROME, flag)
            args[args.index("--profile") + 1] = str(tmp_path / f"p{flag}")
            r = await col.default_runner(args)
            assert r["blocked"] is want_blocked and r["posts"] == [], r
        # public pages built by JavaScript are read after they render, and parse into IPO rows
        out = await src.browser_html(f"{base}/js_table.html")
        rows = src.gmp_rows(out)
        assert [(r["name"], r["gmp"], r["price_hi"]) for r in rows] == [("Delta Rail IPO", 21.0, 140.0)]
    finally:
        srv.shutdown()


# ---------- progress bars (jobs) ----------
async def test_tracked_requests_show_up_as_running_jobs_then_done_and_failures_are_recorded():
    from app.data import jobs
    from app.data.models import JobRecord
    dbmod.init_engine("sqlite:///:memory:")
    ctx = dbmod.session_ctx if hasattr(dbmod, "session_ctx") else None
    from app.deps import _session_ctx
    ctx = _session_ctx
    seen = []
    async with jobs.tracked(ctx, "ipo_sync") as progress:
        progress(0.4, "Reading GMP")
        with ctx() as s:
            seen.append(jobs.active(s))
    with ctx() as s:
        j = jobs.active(s)[0]
    assert seen[0][0]["status"] == "running" and seen[0][0]["progress"] == 0.4 and seen[0][0]["detail"] == "Reading GMP" and seen[0][0]["label"] == "Updating IPOs and GMP"
    assert j["status"] == "done" and j["progress"] == 1.0                                    # finished a moment ago: still listed, so a quick job is seen
    with pytest.raises(RuntimeError):
        async with jobs.tracked(ctx, "ipo_backfill"):
            raise RuntimeError("boom")
    with ctx() as s:
        bad = s.query(JobRecord).filter(JobRecord.kind == "ipo_backfill").one()
        assert bad.status == "failed" and "boom" in bad.error
        old = s.query(JobRecord).filter(JobRecord.kind == "ipo_sync").one()
        old.finished = int(time.time()) - 60
        s.add(JobRecord(id="stuck", kind="x", status="running", created=int(time.time())))
        s.commit()
        assert {x["kind"] for x in jobs.active(s)} == {"ipo_backfill", "x"}                    # old finished jobs drop off; running and just-failed ones stay
    assert jobs.reap(ctx) == 1  # only the stuck one
    with ctx() as s:
        assert s.get(JobRecord, "stuck").status == "failed"
    assert jobs.label_of("sched:ipo_gmp") == "Scheduled: ipo gmp"


def test_long_actions_report_progress_through_the_api(client):
    s = next(dbmod.get_session())
    seed_ipo(s)
    s.close()
    assert client.post("/ipo/sync").status_code == 200                                         # no sources configured here: still completes
    act = client.get("/jobs/active").json()
    assert any(j["kind"] == "ipo_sync" and j["status"] == "done" for j in act)
    r = client.post("/ipo/backfill?until_done=true").json()
    assert r["ipos"] == 1 and any(j["kind"] == "ipo_backfill" for j in client.get("/jobs/active").json())


def test_subscription_snapshots_gmp_table_and_paste(client):
    from app.data.models import Ipo
    from app.ipo import service as svc
    s = next(dbmod.get_session())
    if True:
        i = Ipo(key="acme", name="Acme Ltd", segment="mainboard", price_hi=100.0, lot_size=150, sources="[]")
        s.add(i)
        s.flush()
        svc.add_sub(s, i, "2025-03-03", "retail", 1.2, "t")
        svc.add_sub(s, i, "2025-03-04", "retail", 3.4, "t")
        svc.add_sub(s, i, "2025-03-04", "qib", 50.0, "t")
        svc.add_gmp(s, i.id, "2025-03-03", 20, "a", "site")
        svc.add_gmp(s, i.id, "2025-03-03", 30, "b", "site")
        s.commit()
        iid = i.id
    s.close()
    d = client.get(f"/ipo/{iid}").json()
    sub = d["subscription"]
    assert [r["retail"] for r in sub["days"]] == [1.2, 3.4] and sub["latest"]["retail"] == 3.4 and sub["latest"]["qib"] == 50.0
    assert abs(sub["retail_chance"] - 1 / 3.4) < 1e-9 and sub["lot_cost"] == 15000
    t = d["gmp"]["table"][0]
    assert (t["lo"], t["hi"], t["gmp"], t["implied"], t["n"]) == (20, 30, 25, 125, 2)
    assert d["gmp"]["summary"]["peak"] == 25
    r = client.post("/ipo/subscription", json={"text": "Acme Limited, 2025-03-05, 10.5, 20, -, 30"}).json()
    assert r["added"] == 3
    assert client.get(f"/ipo/{iid}").json()["subscription"]["latest"]["total"] == 30
    assert client.post("/ipo/subscription", json={"ipo_id": iid, "retail": 5}).json()["added"] == 1
