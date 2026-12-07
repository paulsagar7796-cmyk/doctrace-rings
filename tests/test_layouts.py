"""The table reader on layouts unlike the fictional banks': split headers, an Amount
column with Dr/Cr, no readable header, and newest-first order. All data is made up."""

from __future__ import annotations

import pymupdf

from doctrace.checks import balance
from doctrace.parse.pdf import parse_pdf
from doctrace.parse.statement import parse_statement

# (date, narration, debit, credit, balance), oldest first, opening balance 10,000.00
ROWS = [
    ("01/04/2026", "UPI/CR/612345678901/FICTION", None, "2,500.00", "12,500.00"),
    ("03/04/2026", "ATM WDL KAVERI", "1,000.00", None, "11,500.00"),
    ("05/04/2026", "NEFT/XKNBN12345678901/PAYROLL", None, "38,000.00", "49,500.00"),
    ("09/04/2026", "UPI/DR/612345678902/GROCER", "450.50", None, "49,049.50"),
    ("12/04/2026", "IMPS/P2A/612345678903/RENT", "15,000.00", None, "34,049.50"),
    ("20/04/2026", "UPI/CR/612345678904/REFUND", None, "199.50", "34,249.00"),
]


def right(page: pymupdf.Page, x: float, y: float, text: str, size: float = 8) -> None:
    """Write text right-aligned at x, as statements print amounts."""
    page.insert_text((x - pymupdf.get_text_length(text, fontsize=size), y), text,
                     fontsize=size)


def make(layout: str, rows=ROWS, newest_first: bool = False) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((40, 60), "Fictional Kaveri National Bank - account statement",
                     fontsize=10)
    y = 100
    if layout == "split_header":
        for x, a, b in ((40, "Txn", "Date"), (120, "Description", ""), (350, "Debit", ""),
                        (420, "Credit", ""), (500, "Balance", "")):
            page.insert_text((x, y), a, fontsize=8)
            if b:
                page.insert_text((x, y + 10), b, fontsize=8)
        y += 26
    elif layout == "amount_drcr":
        for x, h in ((40, "Date"), (120, "Description"), (330, "Amount(INR)"), (400, "Type"),
                     (480, "Balance")):
            page.insert_text((x, y), h, fontsize=8)
        y += 16
    seq = list(reversed(rows)) if newest_first else rows
    for date, text, debit, credit, bal in seq:
        page.insert_text((40, y), date, fontsize=8)
        page.insert_text((120, y), text, fontsize=8)
        if layout == "amount_drcr":
            right(page, 380, y, debit or credit)
            page.insert_text((400, y), "DR" if debit else "CR", fontsize=8)
            right(page, 540, y, bal)
        else:
            right(page, 390, y, debit or "-") if debit else page.insert_text((370, y), "-")
            right(page, 460, y, credit) if credit else page.insert_text((440, y), "-")
            right(page, 540, y, bal)
        y += 16
    data = doc.tobytes()
    doc.close()
    return data


def edited(rows=ROWS, i: int = 2, new: str = "83,000.00"):
    out = list(rows)
    d, t, deb, cred, bal = out[i]
    out[i] = (d, t, deb, new, bal)
    return out


def read(data: bytes):
    return parse_statement(parse_pdf(data))


def test_each_layout_reads_every_row_and_balances():
    for layout, newest in (("split_header", False), ("amount_drcr", True), ("none", False)):
        st = read(make(layout, newest_first=newest))
        assert len(st.txns) == len(ROWS), layout
        assert sum(t.credit is not None for t in st.txns) == 3, layout
        assert balance.run(st) == [], layout


def test_edited_amount_is_located_in_each_layout():
    for layout, newest in (("split_header", False), ("amount_drcr", True), ("none", False)):
        found = balance.run(read(make(layout, edited(), newest_first=newest)))
        assert [f.check_id for f in found] == ["integrity.running_balance"], layout
        assert found[0].evidence["credit"] == 83000.0, layout
        assert found[0].bbox is not None, layout
