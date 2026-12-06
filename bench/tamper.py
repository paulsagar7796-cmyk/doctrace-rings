"""Development-only tampering, imitating the common ways statements are edited.

These are our own simulated "editors". Real PDF editors used to make the private
test set are held out (see bench/config.toml) and never used here.

Kinds:
  overlay  - white box over an amount, new amount typed on top, saved incrementally
  redact   - amount removed and retyped, whole file rewritten, editor's name in metadata
  careful  - amount changed AND every later balance fixed, original metadata copied back
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from doctrace.money import group_indian, parse_amount

BASE14 = {"Courier": "cour", "Courier-Bold": "cobo", "Helvetica": "helv", "Helvetica-Bold": "hebo",
          "Times-Roman": "tiro", "Times-Bold": "tibo"}


@dataclass(frozen=True)
class Kit:
    """A forger's habits: the tool, font and style they leave behind (their 'DNA')."""

    name: str
    producer: str
    kind: str  # overlay | redact | careful | rebuild
    font: str | None = None  # None = reuse the document's own font
    size_delta: float = 0.0


KITS = {
    "quickedit": Kit("quickedit", "PDFQuickEdit 2.3", "overlay", font="helv", size_delta=0.4),
    "clearedit": Kit("clearedit", "ClearEdit Pro 5.0", "redact", font="tiro"),
    "silentfix": Kit("silentfix", "", "careful"),
    "stmtmaker": Kit("stmtmaker", "QuickStatement Maker 1.4", "rebuild", font="helv"),
    "docforge": Kit("docforge", "DocForge Studio 2.1", "rebuild", font="tiro"),
}


@dataclass
class Edit:
    page: int
    old: str
    new: str
    bbox: tuple[float, float, float, float]


def _spans(page: pymupdf.Page):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            yield from line["spans"]


def _style(doc: pymupdf.Document) -> str:
    return "indian" if any("," in s["text"] for _, s in _amount_spans(doc)) else "plain"


def _fmt(value: float, style: str) -> str:
    return group_indian(value) if style == "indian" else f"{value:.2f}"


def _retype(page: pymupdf.Page, span: dict, new_text: str, kit: Kit, mode: str) -> None:
    rect = pymupdf.Rect(span["bbox"])
    font = kit.font or BASE14.get(span["font"].split("+")[-1], "helv")
    size = span["size"] + kit.size_delta
    right = rect.x1
    baseline = span["origin"][1]
    if mode == "overlay":
        page.draw_rect(rect + (-1, -0.5, 1, 0.5), color=None, fill=(1, 1, 1), overlay=True)
    else:
        page.add_redact_annot(rect + (-0.5, 0, 0.5, 0), fill=False)
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                              graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    width = pymupdf.get_text_length(new_text, fontname=font, fontsize=size)
    page.insert_text((right - width, baseline), new_text, fontname=font, fontsize=size)


def _amount_spans(doc: pymupdf.Document):
    """(page index, span) for every amount on the right-hand side of a table row."""
    out = []
    for p, page in enumerate(doc):
        for span in _spans(page):
            text = span["text"].strip()
            if parse_amount(text) is not None and span["bbox"][0] > 330:
                out.append((p, span))
    return out


def _rows(spans):
    """Group amount spans into rows: [(page, y, [spans left to right])]."""
    rows: dict[tuple[int, int], list] = {}
    for p, s in spans:
        rows.setdefault((p, round(s["origin"][1])), []).append(s)
    return [(p, y, sorted(v, key=lambda s: s["bbox"][0])) for (p, y), v in sorted(rows.items())]


def edit_statement(src: Path, dst: Path, kit: Kit, rng: random.Random,
                   prefer_credit_x: float | None = None) -> Edit | None:
    """Inflate one credit (or any amount) and save the file the way the kit would."""
    dst.write_bytes(src.read_bytes())
    doc = pymupdf.open(dst)
    style = _style(doc)
    rows = [r for r in _rows(_amount_spans(doc)) if len(r[2]) == 2]  # amount + balance
    if not rows:
        doc.close()
        return None
    credits = [r for r in rows
               if prefer_credit_x and abs(r[2][0]["bbox"][2] - prefer_credit_x) < 8]
    p, target_y, (amount_span, _) = rng.choice(credits or rows)
    old_text = amount_span["text"].strip()
    old = parse_amount(old_text)
    new = round(old * rng.choice([2, 2.5, 3, 4]) / 100) * 100 + round(old % 1, 2)
    new_text = _fmt(new, style)
    edit = Edit(p, old_text, new_text, tuple(amount_span["bbox"]))
    meta = {k: v for k, v in doc.metadata.items() if k not in ("format", "encryption")}

    if kit.kind == "overlay":
        _retype(doc[p], amount_span, new_text, kit, "overlay")
        meta.update(producer=kit.producer, modDate="D:20261120113000+05'30'")
        doc.set_metadata(meta)
        doc.save(dst, incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
        doc.close()
        return edit

    delta = new - old
    _retype(doc[p], amount_span, new_text, kit, "redact")
    if kit.kind == "careful":
        # fix every later balance (and the closing balance) so the arithmetic still adds up
        for rp, ry, spans in _rows(_amount_spans(doc)):
            if (rp, ry) < (p, target_y):
                continue
            bal = spans[-1]
            value = parse_amount(bal["text"].strip())
            _retype(doc[rp], bal, _fmt(value + delta, style), kit, "redact")
    else:
        meta.update(producer=kit.producer, modDate="D:20261120113000+05'30'")
    doc.set_metadata(meta)
    tmp = dst.with_suffix(".tmp.pdf")
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    tmp.replace(dst)
    return edit


def edit_payslip(src: Path, dst: Path, mode: str, rng: random.Random,
                 values: dict[str, float]) -> dict[str, float]:
    """mode 'net_only': raise net pay only. 'consistent': raise basic, gross, net but not PF."""
    v = dict(values)
    bump = float(rng.randrange(15000, 40000, 1000))
    if mode == "net_only":
        v["net"] += bump
    else:
        v["basic"] += bump
        v["gross"] += bump
        v["net"] += bump
    doc = pymupdf.open(src)
    page = doc[0]
    for key in ("basic", "gross", "net"):
        if v[key] == values[key]:
            continue
        old_text = group_indian(values[key])
        span = next((s for s in _spans(page) if s["text"].strip() == old_text), None)
        if span is not None:
            _retype(page, span, group_indian(v[key]), Kit("pay", "", "redact"), "redact")
    doc.set_metadata({"producer": "ClearEdit Pro 5.0", "creator": "Zenith Payroll",
                      "modDate": "D:20261120113000+05'30'"})
    doc.save(dst, garbage=3, deflate=True)
    doc.close()
    return v
