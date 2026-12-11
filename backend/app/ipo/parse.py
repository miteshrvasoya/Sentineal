"""Reading IPO websites: HTML tables -> rows, plus tolerant number / date / name helpers.

Websites change their layout often, so nothing here depends on column POSITIONS: columns are found by the words in their headers.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from html.parser import HTMLParser

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


class _Tables(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._stack: list[list[list[str]]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:  # type: ignore[type-arg]
        if tag == "table":
            self._stack.append([])
        elif tag == "tr" and self._stack:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag in ("script", "style"):
            self._skip += 1
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None and self._stack:
            if self._row:
                self._stack[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._stack:
            t = self._stack.pop()
            if t:
                self.tables.append(t)
        elif tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._cell is not None and not self._skip:
            self._cell.append(data)


def tables(html: str) -> list[list[list[str]]]:
    p = _Tables()
    try:
        p.feed(html)
        p.close()
    except Exception:  # noqa: BLE001  (malformed markup: keep what was read)
        pass
    return p.tables


def parse_date(s: str | None, default_year: int | None = None) -> str | None:
    """'Jan 5, 2025', '05 Jan 2025', '5-Jan-25', '2025-01-05', '05/01/2025', 'Jan 5' (needs default_year) -> 'YYYY-MM-DD'."""
    if not s:
        return None
    t = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s.strip().lower())
    t = re.sub(r"[,.]", " ", t)
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        return _iso(int(m[1]), int(m[2]), int(m[3]))
    m = re.search(r"\b(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})\b", t)
    if m:
        y = int(m[3]) + (2000 if int(m[3]) < 100 else 0)
        return _iso(y, int(m[2]), int(m[1]))
    m = re.search(r"\b(\d{1,2})[\s\-]*([a-z]{3})[a-z]*[\s\-]*(\d{2,4})?\b", t)
    if m and m[2] in MONTHS:
        y = int(m[3]) if m[3] else default_year
        y = y + 2000 if y is not None and y < 100 else y
        return _iso(y, MONTHS[m[2]], int(m[1])) if y else None
    m = re.search(r"\b([a-z]{3})[a-z]*\s+(\d{1,2})(?:\s+(\d{4}))?\b", t)
    if m and m[1] in MONTHS:
        y = int(m[3]) if m[3] else default_year
        return _iso(y, MONTHS[m[1]], int(m[2])) if y else None
    return None


def _iso(y: int | None, mo: int, d: int) -> str | None:
    try:
        return date(y or 0, mo, d).isoformat()
    except ValueError:
        return None


def num(s: str | None) -> float | None:
    """First number in a cell: '₹ 1,245.50', '45 (12.3%)', '-5', '12.5x', '₹95 to ₹100' -> first. '--', 'NA', '' -> None."""
    if not s:
        return None
    t = s.replace(",", "").replace("−", "-")
    m = re.search(r"-?\d+(?:\.\d+)?", t)
    return float(m[0]) if m else None


def price_band(s: str | None) -> tuple[float | None, float | None]:
    if not s:
        return None, None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))]
    if not nums:
        return None, None
    return (nums[0], nums[-1]) if len(nums) > 1 else (nums[0], nums[0])


STRIP = re.compile(r"\b(ipo|limited|ltd|pvt|private|public|sme|bse|nse|emerge|mainboard|main board|india|the)\b|\(.*?\)", re.I)


def norm_name(name: str) -> str:
    """Name used to recognise the same company across websites: 'Ola Electric Mobility Ltd IPO (SME)' -> 'ola electric mobility'."""
    s = STRIP.sub(" ", name.lower().replace("&", " and ")).replace(".", "")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s)).strip()


def same_company(a: str, b: str) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    from difflib import SequenceMatcher
    if len(a) >= 6 and len(b) >= 6 and (a in b or b in a) and abs(len(a) - len(b)) <= 12:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.9


def segment_of(*texts: str) -> str:
    return "sme" if re.search(r"\bsme\b|emerge", " ".join(texts), re.I) else "mainboard"


def map_table(table: list[list[str]], spec: dict[str, str]) -> list[dict[str, str]]:
    """Rows of one table as dicts. `spec` maps our field -> regex matched against the header text (first match wins per column)."""
    for hi, head in enumerate(table[:6]):
        cols: dict[str, int] = {}
        for ci, h in enumerate(head):
            for field, rx in spec.items():
                if field not in cols and re.search(rx, h, re.I):
                    cols[field] = ci
                    break
        if "name" in cols and len(cols) >= 3:
            out = []
            for row in table[hi + 1:]:
                if len(row) <= cols["name"] or not row[cols["name"]].strip():
                    continue
                out.append({f: (row[c].strip() if c < len(row) else "") for f, c in cols.items()})
            return out
    return []


def best_rows(html: str, spec: dict[str, str]) -> list[dict[str, str]]:
    """The table on the page that yields the most rows with this header spec."""
    best: list[dict[str, str]] = []
    for t in tables(html):
        rows = map_table(t, spec)
        if len(rows) > len(best):
            best = rows
    return best


def today_ist() -> str:
    from app.data import calendar as cal
    return datetime.now(cal.IST).date().isoformat()
