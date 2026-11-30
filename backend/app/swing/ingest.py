"""Store captured posts: validate, dedupe, extract calls. Every source (extension, logged-in browser, paste, CSV) comes through here."""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models import Signal, SignalAuthor, SignalCall
from app.swing import extract as ex

RETRO_HOURS = 24            # captured later than this after posting => "retrospective": cannot prove skill (you may have kept only winners)
MAX_TEXT = 2000
HANDLE = re.compile(r"^[A-Za-z0-9_.\-]{1,40}$")
SOURCES = {"extension", "browser", "paste", "csv", "news"}


class IngestError(ValueError):
    pass


def text_hash(text: str) -> str:
    return hashlib.sha1(re.sub(r"\s+", " ", ex.clean(text).lower()).encode()).hexdigest()[:16]


def parse_time(v: Any) -> int:
    """ISO 8601 (with Z or offset), 'YYYY-MM-DD HH:MM' (taken as IST) or epoch seconds/milliseconds -> UTC epoch seconds."""
    if isinstance(v, int | float):
        return int(v / 1000) if v > 1e11 else int(v)
    s = str(v or "").strip()
    if not s:
        raise IngestError("missing time")
    if re.fullmatch(r"\d{9,13}", s):
        return parse_time(int(s))
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        raise IngestError(f"unreadable time {s!r}") from None
    if dt.tzinfo is None:
        from app.data.calendar import IST
        dt = dt.replace(tzinfo=IST)
    return int(dt.astimezone(UTC).timestamp())


def normalize(raw: dict[str, Any], source: str, now: int) -> dict[str, Any]:
    handle = str(raw.get("handle", "")).strip().lstrip("@")
    if not HANDLE.match(handle):
        raise IngestError("missing or invalid handle")
    text = str(raw.get("text", "")).strip()
    if not text:
        raise IngestError("empty text")
    posted = parse_time(raw.get("posted_at"))
    if posted > now + 300:
        raise IngestError("post time is in the future")
    if posted < now - 6 * 365 * 86400:
        raise IngestError("post is older than 6 years")
    platform = str(raw.get("platform") or "x").lower()[:12]
    th = text_hash(text)
    pid = str(raw.get("post_id") or "").strip()[:40] or hashlib.sha1(f"{platform}|{handle.lower()}|{posted}|{th}".encode()).hexdigest()[:20]
    return {"platform": platform, "post_id": pid, "handle": handle.lower(), "display_name": str(raw.get("display_name", ""))[:80], "posted_at": posted, "text": text[:MAX_TEXT],
            "text_hash": th, "url": str(raw.get("url", ""))[:300], "has_image": bool(raw.get("has_image")), "is_repost": bool(raw.get("is_repost")), "source": source}


def _author(db: Session, platform: str, handle: str, name: str, now: int, tracked: int = 1) -> SignalAuthor:
    a = db.scalar(select(SignalAuthor).where(SignalAuthor.platform == platform, SignalAuthor.handle == handle))
    if a is None:
        a = SignalAuthor(platform=platform, handle=handle, display_name=name, tracked=tracked, added_at=now)
        db.add(a)
        db.flush()
    elif name and not a.display_name:
        a.display_name = name
    return a


def store_calls(db: Session, sig: Signal, post: ex.ExtractedPost) -> int:
    for c in post.calls:
        db.add(SignalCall(signal_id=sig.id, symbol=c.symbol, direction=c.direction, entry_lo=c.entry_lo, entry_hi=c.entry_hi, target=c.target, target2=c.target2, stop=c.stop,
                          horizon_days=c.horizon_days, confidence=c.confidence, extractor=ex.VERSION, flags=json.dumps(sorted(set(c.flags + post.flags)))))
    return len(post.calls)


def ingest(db: Session, items: list[dict[str, Any]], source: str = "paste", now: int | None = None) -> dict[str, Any]:
    if source not in SOURCES:
        raise IngestError(f"source must be one of {sorted(SOURCES)}")
    now = now or int(time.time())
    out = {"received": len(items), "new": 0, "duplicate": 0, "invalid": 0, "calls": 0, "retrospective": 0, "by_kind": {}, "errors": []}
    seen_hash: dict[tuple[str, str], int] = {}
    for raw in items:
        try:
            n = normalize(raw, source, now)
        except IngestError as e:
            out["invalid"] += 1
            if len(out["errors"]) < 5:
                out["errors"].append(str(e))
            continue
        if db.scalar(select(Signal.id).where(Signal.platform == n["platform"], Signal.post_id == n["post_id"])):
            out["duplicate"] += 1
            continue
        a = _author(db, n["platform"], n["handle"], n["display_name"], now, tracked=0 if n["is_repost"] else 1)      # someone merely reposted is not an account you follow
        dup = db.scalar(select(Signal.id).where(Signal.author_id == a.id, Signal.text_hash == n["text_hash"], Signal.posted_at >= n["posted_at"] - 86400,
                                                Signal.posted_at <= n["posted_at"] + 86400))
        if dup or seen_hash.get((a.handle, n["text_hash"])) is not None and abs(seen_hash[(a.handle, n["text_hash"])] - n["posted_at"]) <= 86400:
            out["duplicate"] += 1                           # same words by the same author within a day (reposts, copies)
            continue
        seen_hash[(a.handle, n["text_hash"])] = n["posted_at"]
        post = ex.extract(n["text"], n["has_image"])
        retro = int(now - n["posted_at"] > RETRO_HOURS * 3600)
        sig = Signal(platform=n["platform"], post_id=n["post_id"], author_id=a.id, posted_at=n["posted_at"], collected_at=now, url=n["url"], text=n["text"], text_hash=n["text_hash"],
                     kind=post.kind, retrospective=retro, has_image=int(n["has_image"]), is_repost=int(n["is_repost"]), source=source, flags=json.dumps(post.flags))
        db.add(sig)
        db.flush()
        out["calls"] += store_calls(db, sig, post) if post.kind == "call" else 0
        out["new"] += 1
        out["retrospective"] += retro
        out["by_kind"][post.kind] = out["by_kind"].get(post.kind, 0) + 1
    db.commit()
    return out


def reextract(db: Session) -> int:
    """Re-run extraction on every stored post (after improving the rules). Outcomes are recomputed separately."""
    from app.data.models import CallOutcome
    db.query(CallOutcome).delete()
    db.query(SignalCall).delete()
    n = 0
    for sig in db.scalars(select(Signal)):
        post = ex.extract(sig.text, bool(sig.has_image))
        sig.kind, sig.flags = post.kind, json.dumps(post.flags)
        db.flush()
        if post.kind == "call":
            n += store_calls(db, sig, post)
    db.commit()
    return n


def parse_csv(text: str) -> list[dict[str, Any]]:
    """CSV or JSON lines pasted by the user. Columns: handle, posted_at, text[, url, post_id]. A header row is optional."""
    import csv
    import io
    text = text.strip()
    if not text:
        return []
    if text.startswith("[") or text.startswith("{"):
        data = json.loads(text)
        return data if isinstance(data, list) else [data]
    rows = list(csv.reader(io.StringIO(text)))
    if rows and rows[0] and rows[0][0].strip().lower() in ("handle", "author", "username", "user"):
        head = [h.strip().lower() for h in rows[0]]
        return [dict(zip(head, r, strict=False)) | {"handle": r[head.index(next(h for h in head if h in ("handle", "author", "username", "user")))]} for r in rows[1:] if r]
    out = []
    for r in rows:
        if len(r) >= 3:
            out.append({"handle": r[0], "posted_at": r[1], "text": ",".join(r[2:]) if len(r) > 3 and not r[3].startswith("http") else r[2], "url": r[3] if len(r) > 3 and r[3].startswith("http") else ""})
    return out
