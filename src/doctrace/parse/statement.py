"""Read the transaction table of a bank statement from positioned words.

Works from column headers (Debit/Withdrawal, Credit/Deposit, Balance) found on
each page. If a layout can't be read, it returns a Statement with no rows and
the checks that need rows simply don't run.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

from doctrace.money import parse_amount
from doctrace.parse.pdf import ParsedDoc, Rect, Word, rows

DEBIT_WORDS = {"debit", "debits", "withdrawal", "withdrawals", "dr"}
CREDIT_WORDS = {"credit", "credits", "deposit", "deposits", "cr"}
BALANCE_WORDS = {"balance"}
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
IFSC_LABELLED = re.compile(r"IFSC(?:\s*Code)?\s*[:\-]?\s*([A-Z0-9]{6,14})", re.IGNORECASE)
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


@dataclass
class Txn:
    index: int  # 1-based position in the whole statement
    page: int
    line: int  # 1-based line number within the page's table
    date: date | None
    narration: str
    debit: float | None
    credit: float | None
    balance: float | None
    balance_text: str = ""
    amount_text: str = ""
    balance_bbox: Rect | None = None
    amount_bbox: Rect | None = None
    row_bbox: Rect | None = None
    amount_words: list[Word] = field(default_factory=list)
    balance_word: Word | None = None


@dataclass
class Statement:
    txns: list[Txn] = field(default_factory=list)
    opening_balance: float | None = None
    opening_bbox: Rect | None = None
    opening_page: int | None = None
    closing_balance: float | None = None
    ifsc_codes: list[str] = field(default_factory=list)
    ifsc_labelled: list[str] = field(default_factory=list)
    period: tuple[date, date] | None = None
    hidden_words: list[tuple[Word, Word]] = field(default_factory=list)  # (hidden, visible)

    @property
    def readable(self) -> bool:
        return len(self.txns) >= 3


def parse_date(tokens: list[str]) -> tuple[date | None, int]:
    """Parse a date from the start of a row. Returns (date, tokens used)."""
    if not tokens:
        return None, 0
    t = tokens[0]
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%d-%b-%Y", "%d-%b-%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(t, fmt).date(), 1
        except ValueError:
            pass
    if len(tokens) >= 3 and t.isdigit() and tokens[1][:3].lower() in MONTHS and tokens[2].isdigit():
        try:
            year = int(tokens[2]) + (2000 if len(tokens[2]) == 2 else 0)
            return date(year, MONTHS[tokens[1][:3].lower()], int(t)), 3
        except ValueError:
            return None, 0
    return None, 0


def _union(boxes: list[Rect]) -> Rect:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _overlap_ratio(a: Rect, b: Rect) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return (w * h) / area if area else 0.0


def _header_columns(page_rows: list[list[Word]]) -> tuple[int, dict[str, float]] | None:
    """Find the table header row; return (row index, right edge x of each amount column)."""
    for i, row in enumerate(page_rows):
        cols: dict[str, float] = {}
        for w in row:
            t = w.text.lower().strip(".:()")
            if t in DEBIT_WORDS and "debit" not in cols:
                cols["debit"] = w.bbox[2]
            elif t in CREDIT_WORDS and "credit" not in cols:
                cols["credit"] = w.bbox[2]
            elif t in BALANCE_WORDS and "balance" not in cols:
                cols["balance"] = w.bbox[2]
        if len(cols) == 3:
            return i, cols
    return None


def _dedupe_overlays(row: list[Word], st: Statement) -> list[Word]:
    """If two words sit on top of each other, keep the one drawn last (the visible one)."""
    keep: list[Word] = []
    for w in sorted(row, key=lambda w: w.order):
        clash = next((k for k in keep if _overlap_ratio(k.bbox, w.bbox) > 0.5), None)
        if clash is not None:
            keep.remove(clash)
            st.hidden_words.append((clash, w))
        keep.append(w)
    return sorted(keep, key=lambda w: w.bbox[0])


def parse_statement(pd: ParsedDoc) -> Statement:
    st = Statement()
    text = pd.text()
    st.ifsc_codes = sorted(set(IFSC_RE.findall(text)))
    st.ifsc_labelled = [m.group(1) for m in IFSC_LABELLED.finditer(text)]

    cols: dict[str, float] | None = None
    index = 0
    for p, words in enumerate(pd.words):
        page_rows = rows(words)
        found = _header_columns(page_rows)
        start = 0
        if found:
            start, cols = found[0] + 1, found[1]
        if cols is None:
            continue
        line = 0
        for row in page_rows[start:]:
            row = _dedupe_overlays(row, st)
            tokens = [w.text for w in row]
            lower = " ".join(tokens).lower()
            amounts = [w for w in row if parse_amount(w.text) is not None]
            if st.period is None and "period" in lower:
                dates = []
                for k in range(len(tokens)):
                    d, _ = parse_date(tokens[k:])
                    if d:
                        dates.append(d)
                if len(dates) >= 2:
                    st.period = (dates[0], dates[1])
            if "opening" in lower and amounts and st.opening_balance is None:
                st.opening_balance = parse_amount(amounts[-1].text)
                st.opening_bbox, st.opening_page = amounts[-1].bbox, p
                continue
            if "closing" in lower and amounts:
                st.closing_balance = parse_amount(amounts[-1].text)
                continue
            d, used = parse_date(tokens)
            if d is None:
                if st.txns and st.txns[-1].page == p and not amounts and tokens:
                    st.txns[-1].narration += " " + " ".join(tokens)  # wrapped narration
                continue
            if not amounts:
                continue
            line += 1
            index += 1
            txn = Txn(index, p, line, d, " ".join(
                w.text for w in row[used:] if w not in amounts), None, None, None)
            for w in amounts:
                col = min(cols, key=lambda c: abs(cols[c] - w.bbox[2]))
                value = parse_amount(w.text)
                if col == "balance":
                    txn.balance, txn.balance_text, txn.balance_bbox = value, w.text, w.bbox
                    txn.balance_word = w
                else:
                    setattr(txn, col, value)
                    txn.amount_text, txn.amount_bbox = w.text, w.bbox
                    txn.amount_words.append(w)
            txn.row_bbox = _union([w.bbox for w in row])
            st.txns.append(txn)
    return st
