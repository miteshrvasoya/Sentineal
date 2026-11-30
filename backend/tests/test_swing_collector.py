"""The logged-in browser collector: safety rules (fake runner), and a real end-to-end run against saved X-like pages when Node + Chrome exist."""
import json
import os
import shutil
import threading
from datetime import datetime, timedelta
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.data import calendar as cal
from app.data import db as dbmod
from app.swing import collector as col

FIX = Path(__file__).parent / "fixtures" / "x"
WED_11 = datetime(2026, 3, 4, 11, 0, tzinfo=cal.IST)                 # a trading day, inside market hours
SAT = datetime(2026, 3, 7, 11, 0, tzinfo=cal.IST)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(col, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(col, "PROFILE", tmp_path / "profile")
    (tmp_path / "profile").mkdir()
    (tmp_path / "profile" / ".ql-login").write_text("2026-03-01T00:00:00")
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": "https://x.com/i/lists/1", "swing_max_posts": 150, "swing_headless": True, "swing_chrome_path": ""})())
    dbmod.init_engine("sqlite:///:memory:")
    return next(dbmod.get_session())


def runner_returning(*results):
    q = list(results)
    calls = []

    async def run(args):
        calls.append(args)
        return q.pop(0) if q else q_last[0]
    q_last = [results[-1]]
    run.calls = calls
    return run


OK = {"ok": True, "blocked": False, "seen": 1, "posts": [{"handle": "alice", "post_id": "1", "posted_at": "2026-03-04T03:10:00Z", "text": "Buy $TCS @ 3450 SL 3400 TGT 3550"}]}


def blocked(reason):
    return {"ok": False, "blocked": True, "reason": reason, "posts": [], "seen": 0}


def test_gap_between_runs_depends_on_market_hours_and_daily_cap_applies():
    st = {"runs": {}, "last_run": WED_11.timestamp() - 20 * 60}
    assert col.allowed(WED_11, st)[0] is False and "30 minutes" in col.allowed(WED_11, st)[1]
    assert col.allowed(WED_11, {**st, "last_run": WED_11.timestamp() - 31 * 60})[0] is True
    assert col.allowed(SAT, {"runs": {}, "last_run": SAT.timestamp() - 2 * 3600})[0] is False                      # off-hours: at least 3 hours apart
    assert col.allowed(SAT, {"runs": {}, "last_run": SAT.timestamp() - 3.1 * 3600})[0] is True
    assert col.allowed(WED_11, {"runs": {"2026-03-04": col.DAILY_CAP}})[0] is False
    assert col.in_market_hours(WED_11) and not col.in_market_hours(SAT) and not col.in_market_hours(WED_11.replace(hour=20))


async def test_successful_run_ingests_posts_and_resets_the_pause(env):
    r = await col.run_collect(env, WED_11, runner_returning(OK))
    assert r["ok"] and r["new"] == 1 and r["calls"] == 1
    st = col.load_state()
    assert st["consecutive_blocks"] == 0 and st["blocked_until"] is None and st["last_result"]["new"] == 1 and st["runs"] == {"2026-03-04": 1}


async def test_every_block_pauses_with_growing_waits_and_nothing_runs_while_paused(env):
    run = runner_returning(blocked("rate_limited"))
    t = WED_11
    waits = []
    for _ in range(6):
        r = await col.run_collect(env, t, run, force_interval=True)
        assert r["blocked"] and r["reason"] == "rate_limited"
        waits.append(r["paused_minutes"])
        t = t + timedelta(minutes=waits[-1] + 1)
    assert waits == [30, 60, 120, 240, 480, 480]
    n = len(run.calls)
    r = await col.run_collect(env, t - timedelta(minutes=10), run, force_interval=True)                 # asked by hand while paused: refuses
    assert r["skipped"] and "Paused" in r["message"] and len(run.calls) == n
    ok = await col.run_collect(env, t + timedelta(minutes=600), runner_returning(OK), force_interval=True)
    assert ok["ok"] and col.load_state()["consecutive_blocks"] == 0


async def test_login_wall_and_challenge_ask_you_to_log_in_again(env):
    r = await col.run_collect(env, WED_11, runner_returning(blocked("login_required")))
    assert col.load_state()["needs_login"] is True and "make swing-login" in r["message"]
    r2 = await col.run_collect(env, WED_11 + timedelta(hours=2), runner_returning(blocked("error_page")), force_interval=True)
    assert col.load_state()["needs_login"] is False and r2["blocked"]


async def test_setup_problems_are_reported_without_counting_as_blocks(env, monkeypatch):
    r = await col.run_collect(env, WED_11, runner_returning({"ok": False, "error": "playwright_missing"}))
    assert r["skipped"] and "make swing-install" in r["message"] and col.load_state()["consecutive_blocks"] == 0
    shutil.rmtree(col.PROFILE)
    col.PROFILE.mkdir()
    r = await col.run_collect(env, WED_11, runner_returning(OK))
    assert r["skipped"] and "swing-login" in r["message"]
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": "", "swing_max_posts": 1, "swing_headless": True, "swing_chrome_path": ""})())
    assert "SWING_LIST_URL" in (await col.run_collect(env, WED_11, runner_returning(OK)))["message"]


def test_forget_session_deletes_the_cookies_and_resets_the_state(env):
    col.save_state({"blocked_until": 1, "consecutive_blocks": 3, "last_run": 1, "last_result": {}, "runs": {}, "needs_login": True})
    col.forget_session()
    assert not col.PROFILE.exists() and col.load_state()["consecutive_blocks"] == 0


def test_command_line_never_includes_credentials_and_headless_is_opt_in():
    c = col.command("collect", "https://x.com/i/lists/1", 100, headless=False)
    assert "--headless" not in c and "--profile" in c and not any("password" in a.lower() or "token" in a.lower() for a in c)
    assert "--headless" in col.command("collect", "u", 10, headless=True) and "--chrome" in col.command("login", chrome="/usr/bin/chrome")


def test_collector_source_has_no_write_actions():
    """The collector may read and scroll; it must contain no code that clicks, types, likes, follows, posts or reposts."""
    src = (col.TOOL / "collector.cjs").read_text() + (Path(col.ROOT) / "extension" / "extractor.js").read_text() + (Path(col.ROOT) / "extension" / "content.js").read_text()
    for banned in (".click(", ".fill(", ".type(", ".press(", "dispatchEvent", "XMLHttpRequest", "/2/tweets", "favorite_tweet", "CreateTweet"):
        assert banned not in src, banned


# ---------------- real end-to-end against saved pages (needs Node and a Chrome/Chromium) ----------------

CHROME = next((p for p in (os.environ.get("SWING_CHROME_PATH", ""), "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome") if p and Path(p).exists()), "")
NODE_PATH = next((p for p in (os.environ.get("NODE_PATH", ""), "/opt/node-tools/node_modules") if p and (Path(p) / "playwright").exists()), "")
needs_browser = pytest.mark.skipif(not (shutil.which("node") and CHROME and NODE_PATH), reason="needs node, playwright and a Chrome/Chromium (see make swing-install)")


@pytest.fixture(scope="module")
def pages():
    h = partial(SimpleHTTPRequestHandler, directory=str(FIX))
    h.log_message = lambda *a, **k: None
    srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


async def real(url, tmp_path, max_posts=150):
    os.environ["NODE_PATH"] = NODE_PATH
    args = col.command("collect", url, max_posts, headless=True, chrome=CHROME)
    args[args.index("--profile") + 1] = str(tmp_path / "prof")
    return await col.default_runner(args)


@needs_browser
async def test_extractor_reads_a_realistic_timeline_and_skips_ads_images_and_quotes(pages, tmp_path):
    r = await real(f"{pages}/timeline.html", tmp_path)
    assert r["ok"] and not r["blocked"]
    ids = [p["post_id"] for p in r["posts"]]
    assert ids[:5] == ["1001", "1002", "1004", "1005", "1007"] and "1003" not in ids and "1006" not in ids       # the ad and the image-only post are skipped
    assert set(ids) >= {str(2000 + i) for i in range(6)}                                                     # scrolling loaded the later posts
    by = {p["post_id"]: p for p in r["posts"]}
    assert by["1001"]["handle"] == "alice" and by["1001"]["text"] == "Buy $TCS @ 3450 SL 3400 TGT 3550" and by["1001"]["posted_at"].startswith("2026-03-04T03:10")
    assert "🚀" in by["1002"]["text"] and "\n" in by["1002"]["text"] and by["1002"]["has_image"] is True
    assert by["1004"]["is_repost"] is True and by["1004"]["repost_by"] == "Carol" and by["1005"]["is_reply"] is True
    assert by["1007"]["text"] == "Good morning traders"                                                       # not the quoted post's words
    assert len(ids) == len(set(ids))


@needs_browser
@pytest.mark.parametrize("page,reason", [("login.html", "login_required"), ("ratelimit.html", "rate_limited"), ("challenge.html", "challenge"), ("empty.html", "no_posts")])
async def test_walls_are_detected_and_reported_not_fought(pages, tmp_path, page, reason):
    r = await real(f"{pages}/{page}", tmp_path)
    assert r["blocked"] is True and r["reason"] == reason and r["posts"] == [] and r["duration_ms"] < 40_000


@needs_browser
async def test_full_loop_collect_ingest_and_back_off(pages, tmp_path, monkeypatch):
    monkeypatch.setattr(col, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(col, "PROFILE", tmp_path / "prof")
    (tmp_path / "prof").mkdir()
    (tmp_path / "prof" / ".ql-login").write_text("x")
    os.environ["NODE_PATH"] = NODE_PATH
    cfg = {"url": f"{pages}/timeline.html"}
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": cfg["url"], "swing_max_posts": 150, "swing_headless": True, "swing_chrome_path": CHROME})())
    dbmod.init_engine("sqlite:///:memory:")
    s = next(dbmod.get_session())
    now = datetime(2026, 3, 5, 12, 0, tzinfo=cal.IST)
    r = await col.run_collect(s, now)
    assert r["ok"] and r["new"] >= 10 and r["calls"] >= 8
    again = await col.run_collect(s, now + timedelta(minutes=5))
    assert again["skipped"] and "Too soon" in again["message"]
    cfg["url"] = f"{pages}/ratelimit.html"
    b = await col.run_collect(s, now + timedelta(minutes=40))
    assert b["blocked"] and b["paused_minutes"] == 30
    assert json.loads((tmp_path / "state.json").read_text())["consecutive_blocks"] == 1
