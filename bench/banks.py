"""Fictional banks and how each one's statement software writes PDFs.

All names, codes and layouts here are invented for testing. The IFSC-style bank
codes start with X so they can't be mistaken for real banks.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date

import pymupdf

from doctrace.money import group_indian

FICTION_NOTE = "Fictional bank for software testing. Not a real bank or account."


@dataclass(frozen=True)
class BankProfile:
    key: str
    name: str
    code: str  # 4-letter IFSC-style bank code
    producer: str
    creator: str
    font: str  # PyMuPDF base-14 short name for the table
    bold: str
    size: float
    date_fmt: str
    grouping: str  # "indian" or "plain"
    labels: tuple[str, str, str, str, str, str]
    page: tuple[float, float]
    encryption: int
    objstms: bool
    xmp: bool
    rows_per_page: int


BANKS: dict[str, BankProfile] = {
    "knb": BankProfile(
        key="knb", name="Kaveri National Bank", code="XKNB",
        producer="KNB eStatement Engine 3.2", creator="KNB Core Banking 11",
        font="cour", bold="cobo", size=7.2, date_fmt="%d-%m-%Y", grouping="indian",
        labels=("Date", "Narration", "Ref No", "Debit", "Credit", "Balance"),
        page=(595, 842), encryption=pymupdf.PDF_ENCRYPT_AES_256, objstms=True, xmp=True,
        rows_per_page=34,
    ),
    "shb": BankProfile(
        key="shb", name="Sahyadri Bank", code="XSHB",
        producer="Sahyadri DocGen 7.1", creator="SB Statements",
        font="helv", bold="hebo", size=7.5, date_fmt="%d/%m/%Y", grouping="indian",
        labels=("Date", "Description", "Cheque/Ref", "Withdrawal", "Deposit", "Balance"),
        page=(595, 842), encryption=pymupdf.PDF_ENCRYPT_RC4_128, objstms=False, xmp=False,
        rows_per_page=30,
    ),
    "nfb": BankProfile(
        key="nfb", name="Narmada Finance Bank", code="XNFB",
        producer="NFB Reports 2.0", creator="",
        font="tiro", bold="tibo", size=7.8, date_fmt="%d %b %Y", grouping="plain",
        labels=("Txn Date", "Particulars", "Ref No", "Debit", "Credit", "Balance"),
        page=(612, 792), encryption=pymupdf.PDF_ENCRYPT_NONE, objstms=False, xmp=False,
        rows_per_page=28,
    ),
}

# x positions: date, narration, ref (left edges); debit, credit, balance (right edges)
COLUMNS = (36, 92, 300, 410, 480, 556)


@dataclass
class Row:
    when: date
    narration: str
    ref: str
    debit: float | None
    credit: float | None
    balance: float


@dataclass
class Account:
    holder: str
    number: str
    ifsc: str
    branch: str
    start: date
    end: date
    opening: float
    rows: list[Row] = field(default_factory=list)

    @property
    def closing(self) -> float:
        return self.rows[-1].balance if self.rows else self.opening


def fmt_amount(value: float, bank: BankProfile) -> str:
    return group_indian(value) if bank.grouping == "indian" else f"{value:.2f}"


def _right(page: pymupdf.Page, x_right: float, y: float, text: str, font: str, size: float):
    width = pymupdf.get_text_length(text, fontname=font, fontsize=size)
    page.insert_text((x_right - width, y), text, fontname=font, fontsize=size)


def _fit(text: str, font: str, size: float, width: float) -> str:
    while text and pymupdf.get_text_length(text, fontname=font, fontsize=size) > width:
        text = text[:-1]
    return text


def render_statement(bank: BankProfile, acct: Account, path, created: date,
                     producer: str | None = None, creator: str | None = None,
                     font: str | None = None, page_size: tuple[float, float] | None = None,
                     encryption: int | None = None) -> None:
    """Write a statement PDF. Optional overrides let forgery kits imitate a bank badly."""
    font = font or bank.font
    bold = bank.bold if font == bank.font else "hebo"
    w, h = page_size or bank.page
    size = bank.size
    doc = pymupdf.open()
    chunks = [acct.rows[i : i + bank.rows_per_page]
              for i in range(0, len(acct.rows), bank.rows_per_page)] or [[]]
    for n, chunk in enumerate(chunks):
        page = doc.new_page(width=w, height=h)
        y = 48
        if n == 0:
            page.insert_text((36, y), bank.name, fontname=bold, fontsize=15)
            page.insert_text((36, y + 13), FICTION_NOTE, fontname=font, fontsize=6.5)
            y += 34
            info = [
                f"Account Holder : {acct.holder}",
                f"Account Number : {acct.number}",
                f"Branch : {acct.branch}    IFSC : {acct.ifsc}",
                f"Statement Period : {acct.start.strftime(bank.date_fmt)} to "
                f"{acct.end.strftime(bank.date_fmt)}",
            ]
            for line in info:
                page.insert_text((36, y), line, fontname=font, fontsize=size + 0.5)
                y += 11
            y += 8
        page.draw_line((36, y - 8), (w - 36, y - 8), width=0.6)
        for x, label in zip(COLUMNS[:3], bank.labels[:3], strict=True):
            page.insert_text((x, y), label, fontname=bold, fontsize=size)
        for x, label in zip(COLUMNS[3:], bank.labels[3:], strict=True):
            _right(page, x, y, label, bold, size)
        page.draw_line((36, y + 4), (w - 36, y + 4), width=0.6)
        y += 15
        if n == 0:
            page.insert_text((COLUMNS[1], y), "Opening Balance", fontname=font, fontsize=size)
            _right(page, COLUMNS[5], y, fmt_amount(acct.opening, bank), font, size)
            y += 12
        for r in chunk:
            page.insert_text((COLUMNS[0], y), r.when.strftime(bank.date_fmt), fontname=font,
                             fontsize=size)
            page.insert_text((COLUMNS[1], y), _fit(r.narration, font, size, 200), fontname=font,
                             fontsize=size)
            page.insert_text((COLUMNS[2], y), r.ref, fontname=font, fontsize=size)
            if r.debit is not None:
                _right(page, COLUMNS[3], y, fmt_amount(r.debit, bank), font, size)
            if r.credit is not None:
                _right(page, COLUMNS[4], y, fmt_amount(r.credit, bank), font, size)
            _right(page, COLUMNS[5], y, fmt_amount(r.balance, bank), font, size)
            y += 12
        if n == len(chunks) - 1:
            y += 4
            page.insert_text((COLUMNS[1], y), "Closing Balance", fontname=bold, fontsize=size)
            _right(page, COLUMNS[5], y, fmt_amount(acct.closing, bank), bold, size)
        page.insert_text((36, h - 30), f"Page {n + 1} of {len(chunks)}  -  This is a "
                         "computer generated statement.", fontname=font, fontsize=6.5)
    stamp = created.strftime("D:%Y%m%d090000+05'30'")
    doc.set_metadata({
        "producer": producer if producer is not None else bank.producer,
        "creator": creator if creator is not None else bank.creator,
        "title": f"{bank.name} Account Statement",
        "creationDate": stamp, "modDate": stamp,
    })
    if bank.xmp and producer is None:
        doc.set_xml_metadata(
            '<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
            f'xmlns:pdf="http://ns.adobe.com/pdf/1.3/" pdf:Producer="{bank.producer}"/>'
            '</rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
        )
    enc = bank.encryption if encryption is None else encryption
    kwargs = {}
    if enc != pymupdf.PDF_ENCRYPT_NONE:
        kwargs = {"encryption": enc, "owner_pw": f"{bank.key}-owner",
                  "permissions": pymupdf.PDF_PERM_PRINT | pymupdf.PDF_PERM_COPY}
    doc.save(str(path), garbage=3, deflate=True, use_objstms=int(bank.objstms and producer is None),
             **kwargs)
    doc.close()


def ifsc_for(bank: BankProfile, rng: random.Random) -> str:
    return f"{bank.code}0{rng.randint(0, 999999):06d}"
