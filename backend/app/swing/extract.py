"""Turn a post's text into structured calls: which stocks, which direction, entry / target / stop, and what kind of post it is.

Rule based on purpose: deterministic, free, fast, and testable against a hand-labelled set. Post text is UNTRUSTED data: nothing here
executes or obeys it, it is only pattern-matched.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

VERSION = "rules.v1"
NUM = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
RS = r"(?:rs\.?|inr|₹)?\s*"

# Words that are also NSE symbols or very short symbols: need a $cashtag, #hashtag or NSE: prefix to count as a stock.
COMMON_WORDS = frozenset("""all are can for go has it lt on one open page rain idea bel gail ace man now pay sky star time top true trust vip win zee
 ask bank best blue care city core deal edge fine first fort gold good grand great green happy home hub india jet kay lead life link live mark
 max mid mini mother nova oil omni one our pearl pro rich rise rock safe sun super tech tip tree trend ultra union unity vista wave wealth west""".split())
CONTEXT = re.compile(r"\b(buy|sell|long|short|target|tgt|sl|stop\s*loss|stoploss|cmp|entry|breakout|breakdown|support|resistance|swing|btst|positional|chart|accumulate|"
                     r"avoid|bullish|bearish|upside|downside|setup|momentum|rally|crash|add|exit|hold)\b", re.I)

BULL = {"buy": 2, "long": 2, "bullish": 2, "accumulate": 2, "breakout": 2, "breaking out": 2, "btst": 2, "upside": 1, "rocket": 1, "rally": 1, "uptrend": 1, "strong": 1,
        "add on dips": 2, "positive": 1, "bounce": 1, "reversal": 1, "kharid": 2, "tezi": 1, "momentum": 1, "accumulation": 1}
BEAR = {"sell": 2, "short": 2, "bearish": 2, "breakdown": 2, "avoid": 2, "exit": 1, "downside": 1, "weak": 1, "downtrend": 1, "crash": 1, "bech": 2, "mandi": 1,
        "book profit": 1, "falling": 1, "negative": 1}
NEGATE = re.compile(r"\b(?:don'?t|do not|dont|never|not a|no|avoid|stay away from|not)\s+(?:to\s+)?(?:buy|long|buying|going long)\b", re.I)

RECAP = re.compile(r"\b(booked|profit booked|hit (?:the )?(?:tgt|target|t1|t2)|target (?:achieved|done|hit)|tgt (?:done|hit|achieved)|all targets|as (?:i|we) (?:said|told|mentioned|posted)|"
                   r"told you|called (?:it )?at|sl (?:hit|triggered)|stop ?loss (?:hit|triggered)|congrats|congratulations|up \d+% (?:since|from|in)|made \d+%|earned \d+%|"
                   r"posted at|i had (?:said|posted)|results? of my (?:call|pick))\b", re.I)
PROMO = re.compile(r"\b(join (?:my |our |the )?(?:telegram|whatsapp|channel|group)|dm (?:me )?for|dm for|paid (?:group|tips|service)|premium (?:tips|group|calls|membership)|subscribe|"
                   r"course|webinar|link in bio|free tips|sponsored|#ad\b|referral|open (?:a )?demat|use code|discount|limited seats|sebi reg(?:istered)? (?:advisor|ra) ?(?:number|no))\b", re.I)
QUESTION = re.compile(r"(\?\s*$)|\b(thoughts on|what (?:do you|about)|anyone (?:know|tracking|holding)|opinion on|should i|is it (?:good|safe) to|any (?:view|news|update) on)\b", re.I)
INTRADAY = re.compile(r"\b(intraday|scalp|scalping|today only|same day|day trade)\b", re.I)
INDEX_SYMBOLS = frozenset({"NIFTY 50", "NIFTY BANK", "INDIA VIX", "SENSEX", "NIFTY"})
INDEX_RE = re.compile(r"\b(nifty ?50|nifty|bank ?nifty|fin ?nifty|midcpnifty|sensex)\b", re.I)
FNO_RE = re.compile(r"\b\d{4,6}\s?(?:ce|pe)\b|\b(?:ce|pe)\s?\d{4,6}\b|\boptions?\b|\bfut(?:ures)?\b|\bstrike\b", re.I)
CASHTAG = re.compile(r"(?<![A-Za-z0-9_])[$#]([A-Za-z][A-Za-z0-9&\-]{1,14})\b")
NSE_PREFIX = re.compile(r"\bnse\s*:\s*([A-Za-z][A-Za-z0-9&\-]{1,14})\b", re.I)
TOKEN = re.compile(r"(?<![A-Za-z0-9_$#@&])([A-Z][A-Z0-9&\-]{2,14})(?![A-Za-z0-9_])")
HORIZON = re.compile(r"(\d+)\s*(?:-|–|to)\s*(\d+)\s*(day|week|month)s?|(\d+)\s*(day|week|month)s?\b", re.I)

T_ENTRY = re.compile(rf"(?:\bcmp\b|\bentry\b|\baccumulate\b|\bat\b|\bbetween\b|\bbuy(?:\s+(?:at|above|near|around|between|on dips? near))?\b|\bsell(?:\s+(?:at|below|near))?\b|\babove\b|\bbelow\b|\bnear\b|\baround\b|@)"
                     rf"\s*[:\-]?\s*{RS}{NUM}(?:\s*(?:-|–|to)\s*{RS}{NUM})?", re.I)
T_TARGET = re.compile(rf"\b(?:tgts?|targets?|tp|t1|t 1)\b\s*[:\-=]?\s*{RS}{NUM}((?:\s*(?:/|,|-|–|and|&|then)\s*{RS}\d[\d,]*(?:\.\d+)?)*)", re.I)
T_STOP = re.compile(rf"\b(?:sl|stop\s*loss|stoploss|stop)\b\s*[:\-=]?\s*(?:below|above|at|of)?\s*{RS}{NUM}", re.I)


def _num(s: str | None) -> float | None:
    if s is None or s == "":
        return None
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


@dataclass
class ExtractedCall:
    symbol: str
    direction: str = "neutral"
    entry_lo: float | None = None
    entry_hi: float | None = None
    target: float | None = None
    target2: float | None = None
    stop: float | None = None
    horizon_days: int | None = None
    confidence: float = 0.0
    flags: list[str] = field(default_factory=list)


@dataclass
class ExtractedPost:
    kind: str
    calls: list[ExtractedCall] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


@lru_cache
def _universe() -> tuple[frozenset[str], dict[str, str], dict[str, str]]:
    """(symbols, alias -> symbol for multi-word / long names, nickname -> symbol)."""
    from app.search import _norm, universe
    syms, names, nick = set(), {}, {}
    for e in universe():
        syms.add(e.symbol)
        if len(e.core) >= 6 or " " in e.core:
            names.setdefault(e.core, e.symbol)
        for a in e.aliases:
            n = _norm(a)
            if n and (len(n) >= 4 or " " in n):
                nick.setdefault(n, e.symbol)
    return frozenset(syms), names, nick


def clean(text: str) -> str:
    t = re.sub(r"https?://\S+", " ", text or "")
    t = re.sub(r"[​‍️]", "", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def find_symbols(text: str) -> list[tuple[str, str, int]]:
    """[(symbol, how, position)]: how is 'tag' (cashtag/hashtag/NSE:), 'token' (uppercase word in a trading context) or 'name'."""
    syms, names, nick = _universe()
    found: dict[str, tuple[str, int]] = {}
    for m in list(CASHTAG.finditer(text)) + list(NSE_PREFIX.finditer(text)):
        s = m.group(1).upper()
        if s in syms:
            found.setdefault(s, ("tag", m.start()))
    ctx = bool(CONTEXT.search(text))
    for m in TOKEN.finditer(text):
        s = m.group(1)
        if s in syms and s not in found and s.lower() not in COMMON_WORDS and s not in INDEX_SYMBOLS and len(s) >= 3 and ctx:
            if s in ("NIFTY", "SENSEX", "BANKNIFTY", "FINNIFTY"):
                continue
            found[s] = ("token", m.start())
    low = re.sub(r"[^a-z0-9& ]+", " ", text.lower().replace("&", " and "))
    low = re.sub(r"\s+", " ", low)
    for n, s in {**names, **nick}.items():
        if s in found or n in ("nifty", "india", "bank") or " " in s or s in INDEX_SYMBOLS:
            continue
        i = low.find(n)
        if i >= 0 and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", low) and ctx:
            found[s] = ("name", i)
    return sorted(((s, h, p) for s, (h, p) in found.items()), key=lambda x: x[2])


def _direction(seg: str) -> tuple[str, int]:
    low = seg.lower()
    neg = bool(NEGATE.search(seg))
    bull = sum(w for k, w in BULL.items() if re.search(rf"\b{re.escape(k)}\b", low))
    bear = sum(w for k, w in BEAR.items() if re.search(rf"\b{re.escape(k)}\b", low))
    if neg:
        bear += 2
        bull = max(0, bull - 2)
    if bull == bear:
        return "neutral", 0
    return ("bull", bull - bear) if bull > bear else ("bear", bear - bull)


def _levels(seg: str) -> dict:
    out: dict = {}
    m = T_TARGET.search(seg)
    if m:
        out["target"] = _num(m.group(1))
        rest = [_num(x) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", m.group(2) or "")]
        if rest:
            out["target2"] = rest[0]
    m = T_STOP.search(seg)
    if m:
        out["stop"] = _num(m.group(1))
    for m in T_ENTRY.finditer(seg):
        a, b = _num(m.group(1)), _num(m.group(2))
        if a is None:
            continue
        if out.get("target") is not None and a == out.get("target"):
            continue
        if out.get("stop") is not None and a == out.get("stop"):
            continue
        out["entry_lo"], out["entry_hi"] = (min(a, b), max(a, b)) if b else (a, a)
        break
    return out


def _horizon(seg: str) -> int | None:
    if re.search(r"\bbtst\b", seg, re.I):
        return 2
    m = HORIZON.search(seg)
    if not m:
        return None
    if m.group(1):
        n, unit = max(int(m.group(1)), int(m.group(2))), m.group(3).lower()
    else:
        n, unit = int(m.group(4)), m.group(5).lower()
    return n * {"day": 1, "week": 5, "month": 21}[unit]


def relevant(text: str) -> str:
    """Only the sentences that mention a stock or contain a number. Sentences with neither (chatter, or text that tries to give instructions)
    cannot change a call's direction."""
    sents = re.split(r"(?<=[.!?])\s+", text)
    keep = [x for x in sents if re.search(r"\d", x) or find_symbols(x)]
    return " ".join(keep) if keep else text


def _segments(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"\n+|(?<=\S)\s+(?=\d\s*[).:]\s)", text) if p.strip()]
    return parts or [text]


def _consistent(c: ExtractedCall) -> None:
    ref = c.entry_lo
    if c.direction == "bull":
        if c.target is not None and ref is not None and c.target <= ref:
            c.flags.append("levels_inconsistent")
        if c.stop is not None and ref is not None and c.stop >= ref:
            c.flags.append("levels_inconsistent")
    elif c.direction == "bear":
        if c.target is not None and ref is not None and c.target >= ref:
            c.flags.append("levels_inconsistent")
        if c.stop is not None and ref is not None and c.stop <= ref:
            c.flags.append("levels_inconsistent")


PAST = re.compile(r"\b(?:i|we)\s+(?:have\s+)?(?:bought|picked up|added|invested)|\b(?:bought|added|picked up)\b.*\b(?:today|yesterday|last week)\b|\bmy portfolio\b|\bholding (?:since|for)\b", re.I)
LONGTERM = re.compile(r"\blong[- ]term\b|\bmulti-?bagger\b|\b\d+\s*(?:\+\s*)?years?\b|\bretirement\b|\bSIP\b", re.I)


def classify(text: str, has_calls: bool, has_image: bool = False) -> str:
    if PROMO.search(text):
        return "promo"
    if RECAP.search(text):
        return "recap"
    if (PAST.search(text) or LONGTERM.search(text)) and not (T_TARGET.search(text) or T_STOP.search(text)):
        return "other"
    if has_calls:
        return "call"
    if QUESTION.search(text):
        return "question"
    return "other"


def extract(text: str, has_image: bool = False) -> ExtractedPost:
    t = clean(text)
    flags: list[str] = []
    if INDEX_RE.search(t) and not CASHTAG.search(t):
        flags.append("index_call")
    if FNO_RE.search(t):
        flags.append("fno_call")
    if INTRADAY.search(t):
        flags.append("intraday")
    if has_image:
        flags.append("has_image")
    found = find_symbols(t)
    calls: list[ExtractedCall] = []
    segs = _segments(t)
    per_seg: list[tuple[str, list]] = []
    for sg in segs:
        fs0 = find_symbols(sg)
        if len(fs0) > 1:                                    # "BHEL buy 285 tgt 310, NTPC buy 360 tgt 385": each stock gets its own slice
            cuts = [p for _, _, p in fs0] + [len(sg)]
            for i, f in enumerate(fs0):
                per_seg.append((sg[cuts[i]:cuts[i + 1]], [f]))
        else:
            per_seg.append((sg, fs0))
    multi = sum(1 for _, f in per_seg if f) > 1 or len(found) > 1
    post_dir, _ = _direction(relevant(t))
    post_lv = _levels(t)
    for seg, fs in (per_seg if multi else [(t, found)]):
        if not fs:
            continue
        d, _ = _direction(relevant(seg))
        lv = _levels(seg)
        if d == "neutral" and len(fs) == 1 and not multi:
            d, lv = post_dir, post_lv
        for sym, how, _ in fs:
            c = ExtractedCall(symbol=sym, direction=d, horizon_days=_horizon(seg) or _horizon(t),
                              entry_lo=lv.get("entry_lo"), entry_hi=lv.get("entry_hi"), target=lv.get("target"), target2=lv.get("target2"), stop=lv.get("stop"))
            conf = 0.35 if how == "tag" else 0.25 if how == "token" else 0.15
            conf += 0.15 if d != "neutral" else 0.0
            conf += 0.1 * sum(v is not None for v in (c.entry_lo, c.target, c.stop))
            if how == "name":
                c.flags.append("name_match_only")
            c.confidence = round(min(conf, 0.95), 2)
            _consistent(c)
            calls.append(c)
    has_signal = any(c.direction != "neutral" or c.target is not None or c.stop is not None for c in calls)
    kind = classify(t, has_signal, has_image)
    if kind == "call" and not calls:
        kind = "other"
    if kind != "call":
        for c in calls:
            c.flags.append(f"not_a_call:{kind}")
    return ExtractedPost(kind=kind, calls=calls, flags=flags)
