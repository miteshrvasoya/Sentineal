"""Posts about IPOs: which IPO a post is about, what GMP (if any) it states, and how positive it sounds."""
from __future__ import annotations

import re
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.models import Ipo, IpoPost
from app.ipo import parse as P
from app.swing import ingest as ing

CONTEXT = re.compile(r"\b(ipo|gmp|grey market|gray market|subscription|subscribed|allotment|price band|anchor|listing|apply|avoid|issue)\b", re.I)
GENERIC_TAIL = {"technologies", "technology", "industries", "enterprises", "solutions", "services", "infra", "infrastructure", "holdings", "systems", "mobility", "energy",
                "healthcare", "pharma", "foods", "financial", "finance", "retail", "logistics", "power", "global", "limited", "group", "labs", "motors", "engineering"}
GMP_AFTER = re.compile(r"\bgmp\b[^0-9\-+₹\n]{0,18}(?:rs\.?|inr|₹)?\s*([+\-−]?\d{1,5}(?:\.\d+)?)\s*(%)?", re.I)
GMP_BEFORE = re.compile(r"(?:rs\.?|inr|₹)\s*([+\-−]?\d{1,5}(?:\.\d+)?)\s*(?:per share\s*)?\bgmp\b", re.I)


def aliases(key: str) -> list[str]:
    words = key.split()
    out = [key]
    while len(words) > 1 and words[-1] in GENERIC_TAIL:
        words = words[:-1]
        if len(" ".join(words)) >= 6:
            out.append(" ".join(words))
    return out


def _flat(s: str) -> str:
    return " " + re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip() + " "


def matches(text: str, key: str) -> bool:
    """The post names this IPO (words, or as a hashtag like #OlaElectricIPO) AND talks about an IPO-ish thing."""
    if not CONTEXT.search(text):
        return False
    flat = _flat(text)
    compact = flat.replace(" ", "")
    for a in aliases(key):
        if f" {a} " in flat or (len(a.replace(" ", "")) >= 8 and a.replace(" ", "") in compact):
            return True
    return False


def extract_gmp(text: str, issue_price: float | None = None) -> float | None:
    """The premium in rupees the post states ('GMP ₹45', 'GMP: 45', '₹45 GMP', 'GMP 12%' with a known price). None when unclear."""
    t = text.replace("−", "-")
    for rx in (GMP_AFTER, GMP_BEFORE):
        m = rx.search(t)
        if not m:
            continue
        v = float(m.group(1))
        pct = len(m.groups()) > 1 and m.group(2) == "%"
        if pct:
            if not issue_price:
                continue
            v = v / 100 * issue_price
        if issue_price and abs(v) > 3 * issue_price:      # a typo or a different number (e.g. 'GMP 2024')
            continue
        if not issue_price and abs(v) > 5000:
            continue
        return round(v, 2)
    return None


def sentiment_of(texts: list[str]) -> list[float]:
    if not texts:
        return []
    from app.nlp.factory import get_scorer
    return [round(p.score, 3) for p in get_scorer().score(texts)]


def ingest(db: Session, items: list[dict[str, Any]], source: str, hint_ipo_id: int | None = None, now: int | None = None) -> dict[str, Any]:
    """Store posts that are about a known IPO. With `hint_ipo_id` (a search made for that IPO) every post found is stored for it."""
    now = now or int(time.time())
    ipos = list(db.scalars(select(Ipo)))
    by_id = {i.id: i for i in ipos}
    new = dup = bad = skipped = 0
    cand: list[tuple[dict[str, Any], int]] = []
    for raw in items:
        try:
            n = ing.normalize(raw, source if source in ing.SOURCES else "paste", now)
        except ing.IngestError:
            bad += 1
            continue
        if n["is_repost"]:
            skipped += 1
            continue
        ids = [hint_ipo_id] if hint_ipo_id and CONTEXT.search(n["text"]) else [i.id for i in ipos if matches(n["text"], i.key)]
        if not ids:
            skipped += 1
            continue
        for i in ids:
            cand.append((n, i))
    sents = sentiment_of([c[0]["text"] for c in cand])
    for (n, ipo_id), s in zip(cand, sents, strict=True):
        if db.scalar(select(IpoPost.id).where(IpoPost.ipo_id == ipo_id, IpoPost.post_id == n["post_id"])):
            dup += 1
            continue
        ip = by_id[ipo_id]
        db.add(IpoPost(ipo_id=ipo_id, post_id=n["post_id"], handle=n["handle"], posted_at=n["posted_at"], text=n["text"], url=n["url"],
                       gmp=extract_gmp(n["text"], ip.price_hi), sentiment=s, source=source, collected_at=now))
        new += 1
    db.commit()
    return {"new": new, "duplicate": dup, "invalid": bad, "not_about_an_ipo": skipped}


def parse_gmp_lines(text: str) -> list[dict[str, Any]]:
    """Pasted GMP history, one reading per line: 'IPO name, 2025-01-05, 45' (comma, tab or semicolon separated)."""
    out = []
    for line in text.splitlines():
        parts = [p.strip() for p in re.split(r"[,\t;]", line) if p.strip()]
        if len(parts) < 3:
            continue
        d, v = P.parse_date(parts[1]), P.num(parts[2])
        if d and v is not None:
            out.append({"name": parts[0], "day": d, "gmp": v})
    return out


def parse_sub_lines(text: str) -> list[dict[str, Any]]:
    """Pasted subscription, one line per IPO and day: 'IPO name, 2025-01-05, retail, nii, qib, total' (use - for a blank)."""
    out = []
    for line in text.splitlines():
        parts = [p.strip() for p in re.split(r"[,\t;]", line)]
        parts = [p for p in parts if p != ""] if len(parts) < 3 else parts
        if len(parts) < 3:
            continue
        d = P.parse_date(parts[1])
        vals = [P.num(x) if x not in ("-", "") else None for x in parts[2:6]]
        vals += [None] * (4 - len(vals))
        if d and any(v is not None for v in vals):
            out.append({"name": parts[0], "day": d, "retail": vals[0], "nii": vals[1], "qib": vals[2], "total": vals[3]})
    return out
