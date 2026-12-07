"""Indian banking formats: IFSC codes, UPI/IMPS/NEFT references, dates, digit grouping."""

from __future__ import annotations

import re
from collections import Counter

from doctrace.finding import Finding
from doctrace.money import grouping_style
from doctrace.parse.statement import Statement

IFSC_FULL = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
# (name, pattern capturing the reference, rule for a valid reference, plain description)
REFERENCES = [
    ("UPI", re.compile(r"\bUPI/(?:DR|CR)/(\w+)/"), re.compile(r"^\d{12}$"),
     "a 12-digit UPI reference"),
    ("IMPS", re.compile(r"\bIMPS/P2[AM]/(\w+)/"), re.compile(r"^\d{12}$"),
     "a 12-digit IMPS reference"),
    # NEFT UTRs come in a 16-character and a newer 22-character form
    ("NEFT", re.compile(r"\bNEFT/([A-Z]{4}N\w*)/"), re.compile(r"^[A-Z]{4}N(\d{11}|\d{17})$"),
     "a 16- or 22-character NEFT UTR"),
]


def ifsc(st: Statement) -> list[Finding]:
    # a code always has digits; a label followed by a plain word is just layout
    codes = [c for c in st.ifsc_labelled if any(ch.isdigit() for ch in c)]
    bad = [c for c in codes if not IFSC_FULL.match(c)]
    if not bad:
        return []
    return [Finding("integrity.ifsc_format", "integrity", 0.6,
                    f"The IFSC code '{bad[0]}' isn't in the official format (4 letters, a zero, "
                    "then 6 letters or digits).", evidence={"ifsc": bad[0]})]


def references(st: Statement) -> list[Finding]:
    bad = []
    for t in st.txns:
        for name, pattern, rule, desc in REFERENCES:
            m = pattern.search(t.narration)
            if m and not rule.match(m.group(1)):
                bad.append((t, name, m.group(1), desc))
    if not bad:
        return []
    t, name, ref, desc = bad[0]
    sev = 0.6 if len(bad) >= 2 else 0.3
    return [Finding("integrity.reference_format", "integrity", sev,
                    f"{len(bad)} transaction reference(s) don't follow Indian payment formats. "
                    f"For example, page {t.page + 1} line {t.line}: the {name} reference '{ref}' "
                    f"should be {desc}.", t.page, t.row_bbox,
                    {"count": len(bad), "example": ref, "kind": name})]


def date_order(st: Statement) -> list[Finding]:
    out = []
    dated = [t for t in st.txns if t.date]
    for a, b in zip(dated, dated[1:], strict=False):
        if b.date < a.date:
            out.append(Finding("integrity.date_order", "integrity", 0.5,
                               f"Page {b.page + 1}, line {b.line}: the date {b.date:%d-%m-%Y} "
                               f"comes before the previous line's date {a.date:%d-%m-%Y}.",
                               b.page, b.row_bbox))
            break
    if st.period:
        start, end = st.period
        outside = [t for t in dated if not start <= t.date <= end]
        if outside:
            t = outside[0]
            out.append(Finding("integrity.date_period", "integrity", 0.5,
                               f"{len(outside)} transaction(s) fall outside the statement period "
                               f"{start:%d-%m-%Y} to {end:%d-%m-%Y}, e.g. page {t.page + 1} line "
                               f"{t.line}.", t.page, t.row_bbox))
    return out


def grouping(st: Statement) -> list[Finding]:
    """A statement uses one style of digit grouping; one odd amount stands out."""
    words = [w for t in st.txns for w in t.amount_words]
    styles = [(w, grouping_style(w.text)) for w in words]
    big = [(w, s) for w, s in styles if s in ("indian", "western", "plain")
           and float(w.text.replace(",", "")) >= 100000]
    if len(big) < 5:
        return []
    common, _ = Counter(s for _, s in big).most_common(1)[0]
    odd = [w for w, s in big if s != common]
    if not odd or len(odd) > 2:
        return []
    w = odd[0]
    return [Finding("integrity.digit_grouping", "integrity", 0.6,
                    f"On page {w.page + 1}, '{w.text}' uses a different digit grouping from the "
                    f"rest of the statement ({common}).", w.page, w.bbox,
                    {"value": w.text, "usual": common})]


def run(st: Statement) -> list[Finding]:
    if not st.txns and not st.ifsc_labelled:
        return []
    return ifsc(st) + references(st) + date_order(st) + grouping(st)
