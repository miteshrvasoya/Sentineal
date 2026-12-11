"""Browser sync: the REAL extension, loaded into a real Chromium, polls a fake QuantLens server, opens the task page in a background tab, reads it and reports.
Needs node, playwright, a Chromium and xvfb-run (a display); skipped otherwise. Plus the server side of the same protocol, without a browser."""
import json
import os
import shutil
import subprocess
import threading
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.data import calendar as cal
from app.data import db as dbmod
from app.swing import collector as col
from tests import test_swing_collector as t

EXT = Path(col.ROOT) / "extension"
FIX = Path(__file__).parent / "fixtures"
WED_11 = datetime(2026, 3, 4, 11, 0, tzinfo=cal.IST)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(col, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": "https://x.com/i/lists/1", "swing_max_posts": 50, "swing_headless": True, "swing_chrome_path": "", "ipo_x_enabled": False})())
    dbmod.init_engine("sqlite:///:memory:")
    return next(dbmod.get_session())


def test_server_hands_out_one_task_at_a_time_under_the_usual_limits_and_backs_off_after_a_block(env):
    a = col.browser_next(env, WED_11)
    assert a["task"]["kind"] == "list" and a["task"]["url"] == "https://x.com/i/lists/1"
    assert "still being read" in col.browser_next(env, WED_11 + timedelta(minutes=1))["reason"]
    bad = col.browser_report(env, "wrong-id", {"ok": True, "posts": []}, WED_11)
    assert bad["skipped"]
    ok = col.browser_report(env, a["task"]["id"], {"ok": True, "seen": 1, "posts": [{"handle": "alice", "post_id": "1", "posted_at": "2026-03-04T03:10:00Z", "text": "Buy $TCS @ 3450 SL 3400 TGT 3550"}]}, WED_11 + timedelta(minutes=2))
    assert ok["ok"] and ok["new"] == 1 and ok["calls"] >= 1
    assert "Too soon" in col.browser_next(env, WED_11 + timedelta(minutes=10))["reason"]          # same 30-minute rule as the Playwright collector
    b = col.browser_next(env, WED_11 + timedelta(minutes=40))
    assert b["task"]
    blocked = col.browser_report(env, b["task"]["id"], {"ok": False, "blocked": True, "reason": "login_required", "posts": []}, WED_11 + timedelta(minutes=41))
    assert blocked["blocked"] and blocked["paused_minutes"] == 30 and "Log in to X in your browser" in blocked["message"]
    assert "Paused" in col.browser_next(env, WED_11 + timedelta(minutes=60))["reason"]           # and the browser is told to wait, not retried harder


def test_a_task_that_never_reports_back_expires(env):
    a = col.browser_next(env, WED_11)
    assert a["task"]
    again = col.browser_next(env, WED_11 + timedelta(minutes=45))
    assert again["task"] and again["task"]["id"] != a["task"]["id"]


def test_ipo_search_is_chosen_when_there_is_no_list_or_the_list_was_just_read(env, monkeypatch):
    from app.data.models import Ipo
    env.add(Ipo(key="alpha foods", name="Alpha Foods Limited", open_date="2026-03-03", close_date="2026-03-06", price_hi=100, sources="[]"))
    env.commit()
    monkeypatch.setattr(col, "get_settings", lambda: type("S", (), {"swing_list_url": "", "swing_max_posts": 50, "swing_headless": True, "swing_chrome_path": "", "ipo_x_enabled": True})())
    a = col.browser_next(env, WED_11)
    assert a["task"]["kind"] == "ipo" and "x.com/search" in a["task"]["url"] and a["task"]["ipo"] == "Alpha Foods Limited"
    r = col.browser_report(env, a["task"]["id"], {"ok": True, "seen": 1, "posts": [{"handle": "q", "post_id": "9", "posted_at": "2026-03-04T03:00:00Z", "text": "Alpha Foods IPO GMP Rs 20 today"}]}, WED_11 + timedelta(minutes=1))
    assert r["ok"] and r["new"] == 1 and r["ipo"] == "Alpha Foods Limited"
    assert env.query(Ipo).one().x_searched_at > 0


needs = pytest.mark.skipif(not (shutil.which("node") and shutil.which("xvfb-run") and t.CHROME and t.NODE_PATH), reason="needs node, playwright, Chromium and xvfb-run")


@needs
def test_real_extension_reads_a_page_in_a_background_tab_reports_and_closes_it(tmp_path):
    ext = tmp_path / "ext"
    shutil.copytree(EXT, ext)
    m = json.loads((ext / "manifest.json").read_text())
    m["host_permissions"].append("http://127.0.0.1/*")
    m["content_scripts"][0]["matches"].append("http://127.0.0.1/*")
    (ext / "manifest.json").write_text(json.dumps(m))
    got: dict = {}

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(t.FIX), **k)

        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_OPTIONS(self):
            self._json({})

        def do_GET(self):
            if self.path.startswith("/swing/browser/next"):
                self._json({"task": {"id": "t1", "kind": "list", "url": f"http://127.0.0.1:{self.server.server_address[1]}/page/timeline.html", "max_posts": 50, "scrolls": 3}, "reason": ""})
            elif self.path.startswith("/page/"):
                self.path = self.path[5:]
                super().do_GET()
            else:
                self._json({}, 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            got["report"] = json.loads(self.rfile.read(n))
            self._json({"ok": True, "new": len(got["report"]["posts"])})

    class Srv(ThreadingHTTPServer):
        pass
    srv = Srv(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    api = f"http://127.0.0.1:{srv.server_address[1]}"
    env = {**os.environ, "NODE_PATH": t.NODE_PATH}
    try:
        p = subprocess.run(["xvfb-run", "-a", "node", str(FIX / "ext_sync_e2e.cjs"), str(ext), str(tmp_path / "ud"), api, t.CHROME], capture_output=True, text=True, timeout=150, env=env)
    finally:
        srv.shutdown()
    out = json.loads(p.stdout.strip().splitlines()[-1])
    assert out["ok"], (out, p.stderr[-500:])
    r = got["report"]
    assert r["task_id"] == "t1" and r["ok"] and not r["blocked"], (r["reason"], r.get("detail"), out)
    ids = [x["post_id"] for x in r["posts"]]
    assert ids[:3] == ["1001", "1002", "1004"] and len(ids) >= 10
    assert out["tabsAfter"] == 0                                                      # the tab the extension opened was closed again
