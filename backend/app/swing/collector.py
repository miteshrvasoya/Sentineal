"""Runs the logged-in browser collector (tools/swing-collector) politely and records what happened.

Safety rules enforced here, in one place (tested):
  * one run per 30 minutes during market hours, one per 3 hours otherwise, and at most 24 runs a day;
  * after ANY block (login wall, rate limit, challenge, error page, no posts) it stops, and waits 30, 60, 120, 240, then 480 minutes;
  * it never retries harder, never tries to get around a block, and never runs while blocked, not even when asked by hand.
"""
from __future__ import annotations

import asyncio
import json
import shutil
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from app.config import ROOT, get_settings
from app.data import calendar as cal

STATE = ROOT / "data" / "swing_state.json"
PROFILE = ROOT / "data" / "browser-profile"
TOOL = ROOT / "tools" / "swing-collector"
MARKET_GAP = timedelta(minutes=30)
OFF_GAP = timedelta(hours=3)
DAILY_CAP = 24
BACKOFF_MIN = [30, 60, 120, 240, 480]
RUN_TIMEOUT = 240
Runner = Callable[[list[str]], Awaitable[dict[str, Any]]]


def load_state() -> dict[str, Any]:
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {"blocked_until": None, "consecutive_blocks": 0, "last_run": None, "last_result": None, "runs": {}, "needs_login": False}


def save_state(st: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st))


def in_market_hours(now: datetime) -> bool:
    ist = now.astimezone(cal.IST)
    return cal.is_trading_day(ist.date()) and ist.replace(hour=9, minute=0, second=0, microsecond=0) <= ist <= ist.replace(hour=16, minute=30, second=0, microsecond=0)


def allowed(now: datetime, st: dict[str, Any]) -> tuple[bool, str]:
    if st.get("blocked_until") and now.timestamp() < st["blocked_until"]:
        mins = int((st["blocked_until"] - now.timestamp()) / 60) + 1
        return False, f"Paused after the last block ({st.get('last_result', {}).get('reason', 'blocked')}); next try in about {mins} minutes."
    today = now.astimezone(cal.IST).date().isoformat()
    if st.get("runs", {}).get(today, 0) >= DAILY_CAP:
        return False, f"Daily limit of {DAILY_CAP} runs reached."
    last = st.get("last_run")
    if last:
        gap = MARKET_GAP if in_market_hours(now) else OFF_GAP
        if now.timestamp() - last < gap.total_seconds():
            return False, f"Too soon: runs are at least {int(gap.total_seconds() // 60)} minutes apart."
    return True, ""


def installed() -> dict[str, Any]:
    marker = PROFILE / ".ql-login"
    return {"node": bool(shutil.which("node")), "playwright": (TOOL / "node_modules" / "playwright").exists(), "profile": PROFILE.exists(),
            "login_marker": marker.read_text().strip() if marker.exists() else None}


def status(now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(cal.IST)
    st = load_state()
    s = get_settings()
    ok, why = allowed(now, st)
    ins = installed()
    ready = ins["node"] and ins["playwright"] and bool(ins["login_marker"]) and bool(s.swing_list_url)
    return {**ins, "list_url_set": bool(s.swing_list_url), "headless": s.swing_headless, "max_posts": s.swing_max_posts, "ready": ready, "allowed_now": ok and ready, "pause_reason": why,
            "blocked_until": st.get("blocked_until"), "consecutive_blocks": st.get("consecutive_blocks", 0), "needs_login": st.get("needs_login", False),
            "last_run": st.get("last_run"), "last_result": st.get("last_result"), "runs_today": st.get("runs", {}).get(now.astimezone(cal.IST).date().isoformat(), 0)}


def forget_session() -> None:
    shutil.rmtree(PROFILE, ignore_errors=True)
    save_state({"blocked_until": None, "consecutive_blocks": 0, "last_run": None, "last_result": None, "runs": {}, "needs_login": False})


def command(mode: str, url: str = "", max_posts: int = 150, headless: bool = False, chrome: str = "", allow_empty: bool = False) -> list[str]:
    args = ["node", str(TOOL / "collector.cjs"), mode, "--profile", str(PROFILE)]
    if mode == "collect":
        args += ["--url", url, "--max", str(max_posts)]
        if headless:
            args.append("--headless")
        if allow_empty:
            args.append("--allow-empty")
    if chrome:
        args += ["--chrome", chrome]
    return args


def _run_blocking(args: list[str]) -> tuple[bytes, bytes]:
    import subprocess
    p = subprocess.run(args, capture_output=True, cwd=str(TOOL), timeout=RUN_TIMEOUT, check=False)  # noqa: S603
    return p.stdout, p.stderr


async def run_process(args: list[str]) -> tuple[bytes, bytes]:
    """Run a program and wait for it, in a worker thread. (asyncio's own subprocess support does not exist on the Windows event loop that
    uvicorn's reloader uses, and raises NotImplementedError there.) Raises FileNotFoundError or TimeoutError."""
    import subprocess
    try:
        return await asyncio.to_thread(_run_blocking, args)
    except subprocess.TimeoutExpired:
        raise TimeoutError from None


async def default_runner(args: list[str]) -> dict[str, Any]:
    try:
        out, err = await run_process(args)
    except FileNotFoundError:
        return {"ok": False, "error": "node_missing", "detail": "Node.js is not installed"}
    except TimeoutError:
        return {"ok": False, "blocked": True, "reason": "timeout", "posts": []}
    lines = [x for x in out.decode(errors="replace").splitlines() if x.strip()]
    try:
        return json.loads(lines[-1])
    except (IndexError, ValueError):
        return {"ok": False, "error": "crashed", "detail": err.decode(errors="replace")[-300:]}


async def run_collect(db, now: datetime | None = None, runner: Runner | None = None, force_interval: bool = False,  # type: ignore[no-untyped-def]
                      url: str | None = None, handler: Callable[[list[dict[str, Any]], int], dict[str, Any]] | None = None, allow_empty: bool = False) -> dict[str, Any]:
    """One polite collection. Returns a summary; never raises for expected situations.

    By default it reads your private List and stores swing calls. `url` + `handler` let another module (IPO search pages) use the very same
    safety rules, the same login and the same daily budget: all X activity of this app is counted together."""
    now = now or datetime.now(cal.IST)
    s = get_settings()
    st = load_state()
    if not url and not s.swing_list_url:
        return {"ok": False, "skipped": True, "message": "Set SWING_LIST_URL in .env to your private X List address first."}
    ins = installed()
    if not ins["login_marker"]:
        return {"ok": False, "skipped": True, "message": "Not logged in yet. Run `make swing-login` and log in with your secondary account."}
    ok, why = allowed(now, {**st, "last_run": None} if force_interval else st)
    if not ok:
        return {"ok": False, "skipped": True, "message": why}
    res = await (runner or default_runner)(command("collect", url or s.swing_list_url, s.swing_max_posts, s.swing_headless, s.swing_chrome_path, allow_empty))
    if res.get("error") in ("playwright_missing", "node_missing"):
        return {"ok": False, "skipped": True, "message": "The collector is not installed. Run `make swing-install`."}
    return record_result(db, now, st, res, handler)


def record_result(db, now: datetime, st: dict[str, Any], res: dict[str, Any], handler=None, login_hint: str = " Log in again with `make swing-login`.") -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """Book one finished run (from the Playwright collector or from the browser extension): count it, back off after any block, ingest the posts."""
    from app.swing import ingest as ing
    today = now.astimezone(cal.IST).date().isoformat()
    st["runs"] = {today: st.get("runs", {}).get(today, 0) + 1}
    st["last_run"] = now.timestamp()
    summary: dict[str, Any] = {"ok": bool(res.get("ok")), "posts_seen": res.get("seen", 0), "blocked": bool(res.get("blocked")), "reason": res.get("reason"), "duration_ms": res.get("duration_ms")}
    if res.get("blocked") or not res.get("ok"):
        n = st.get("consecutive_blocks", 0) + 1
        st["consecutive_blocks"] = n
        wait = BACKOFF_MIN[min(n - 1, len(BACKOFF_MIN) - 1)]
        st["blocked_until"] = (now + timedelta(minutes=wait)).timestamp()
        st["needs_login"] = res.get("reason") in ("login_required", "challenge")
        summary["message"] = f"Stopped: {res.get('reason') or res.get('error') or 'blocked'}. Pausing for {wait} minutes." + (login_hint if st["needs_login"] else "")
        summary["paused_minutes"] = wait
    else:
        st["consecutive_blocks"], st["blocked_until"], st["needs_login"] = 0, None, False
        summary.update(handler(res.get("posts", []), int(now.timestamp())) if handler else ing.ingest(db, res.get("posts", []), "browser", int(now.timestamp())))
    st["last_result"] = {k: summary.get(k) for k in ("ok", "reason", "posts_seen", "new", "duplicate", "calls", "message", "paused_minutes")} | {"at": now.timestamp()}
    save_state(st)
    return summary


# ---------------- browser sync: the extension runs the collection inside YOUR own, already logged-in Chrome ----------------
TASK_TTL = 600          # a handed-out task that never reports back is forgotten after 10 minutes (it still counted against the budget)


def browser_next(db, now: datetime | None = None) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    """The next page the extension should open in the user's browser, or why there is none. Obeys exactly the same limits as the Playwright collector."""
    import uuid

    from app.ipo import service as isvc
    now = now or datetime.now(cal.IST)
    s = get_settings()
    st = load_state()
    st["browser_seen"] = int(now.timestamp())                 # the extension asked: lets the setup check say it is installed and syncing
    save_state(st)
    task = st.get("browser_task")
    if task and now.timestamp() - task["issued"] < TASK_TTL:
        return {"task": None, "reason": "A page is still being read."}
    ok, why = allowed(now, st)
    if not ok:
        return {"task": None, "reason": why}
    pick: dict[str, Any] | None = None
    last_list = st.get("last_list_run", 0)
    if s.swing_list_url and now.timestamp() - last_list >= 30 * 60:
        pick = {"kind": "list", "url": s.swing_list_url}
    elif s.ipo_x_enabled:
        tgt = isvc.next_x_target(db)
        if tgt:
            pick = {"kind": "ipo", "url": isvc.search_url(tgt[1]), "ipo_id": tgt[0].id, "ipo": tgt[0].name}
    if pick is None:
        return {"task": None, "reason": "Nothing to read right now (set SWING_LIST_URL, or IPO_X_ENABLED=true)."}
    pick |= {"id": uuid.uuid4().hex[:12], "max_posts": s.swing_max_posts, "scrolls": 6, "issued": now.timestamp()}
    st["browser_task"] = pick
    save_state(st)
    return {"task": {k: v for k, v in pick.items() if k != "issued"}, "reason": ""}


def browser_report(db, task_id: str, res: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    from app.data.models import Ipo
    from app.ipo import posts as po
    now = now or datetime.now(cal.IST)
    st = load_state()
    task = st.get("browser_task")
    if not task or task.get("id") != task_id:
        return {"ok": False, "skipped": True, "message": "Unknown or expired task."}
    st["browser_task"] = None
    handler = None
    if task["kind"] == "ipo":
        ipo_id = task["ipo_id"]
        handler = lambda posts, n: {"ipo": task.get("ipo"), **po.ingest(db, posts, "extension", ipo_id, n)}  # noqa: E731
    else:
        st["last_list_run"] = now.timestamp()
    out = record_result(db, now, st, {**res, "ok": bool(res.get("ok")) and not res.get("blocked")}, handler, " Log in to X in your browser, then it carries on by itself.")
    if task["kind"] == "ipo" and out.get("ok"):
        ipo = db.get(Ipo, task["ipo_id"])
        if ipo:
            ipo.x_searched_at = int(now.timestamp())
            db.commit()
    return out
