"""First go/no-go test for DocTrace Rings (strategy steps 8 and 9).

For every PDF it answers two questions:
  1. Does the file show signs of editing?
  2. Does the file match how its bank usually makes PDFs?

Folder layout. The bank is the sub-folder name; use the same names in every set:
  data/private/genuine/<bank>/*.pdf   real statements, exactly as downloaded
  data/private/edited/<bank>/*.pdf    copies a friend edited
  data/private/rebuilt/<bank>/*.pdf   statements retyped from scratch
  data/private/passwords.txt          optional, one password per line

Each genuine file is scored leave-one-out: it is compared only with the other
genuine files from its bank, so the false-alarm count is honest.

The console shows counts and short file IDs only, never names or contents.
Full per-file results go to data/private/results/go_nogo_results.csv.

Usage:
  python experiments/go_nogo.py
  python experiments/go_nogo.py --data-dir path/to/folder
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    sys.exit("PyMuPDF is missing. Run: pip install pymupdf")

SETS = ("genuine", "edited", "rebuilt")
SUBSET_TAG = re.compile(r"^[A-Z]{6}\+")
EDITOR_HINTS = (
    "acrobat", "ilovepdf", "sejda", "smallpdf", "pdfescape", "foxit", "pdf-xchange",
    "nitro", "pdfelement", "wondershare", "libreoffice", "openoffice", "microsoft",
    "word", "google", "skia", "quartz", "canva", "pdf24", "sodapdf", "pdfcandy",
    "ghostscript", "inkscape",
)

# Plain-English text for each reason code.
EDIT_SIGNS = {
    "extra_saves": "saved more times than the bank's genuine files",
    "edit_history": "editing history in the file details",
    "annotations": "annotations added on top of the page",
    "dates_differ": "modified date differs from created date",
    "extra_font_copy": "extra copy of a font, typical of text edits",
    "editor_name": "a PDF editor's name in the file details",
}
BANK_MISMATCH = {
    "producer": "different maker (producer) than the bank's genuine files",
    "creator": "different creator than the bank's genuine files",
    "version": "different PDF version",
    "password": "password protection differs from genuine files",
    "xref": "different internal layout (xref style)",
    "fonts": "fonts never seen in the bank's genuine files",
    "page_size": "page size never seen in the bank's genuine files",
}


@dataclass
class Doc:
    path: Path
    set_name: str
    bank: str
    ok: bool = True
    error: str = ""
    producer: str = ""
    creator: str = ""
    version: str = ""
    encrypted: bool = False
    eof_count: int = 0
    xref_stream: bool = False
    has_history: bool = False
    annots: int = 0
    dates_differ: bool = False
    fonts: frozenset[str] = frozenset()
    max_font_copies: int = 0
    page_sizes: frozenset[str] = frozenset()
    meta_text: str = ""

    @property
    def short_id(self) -> str:
        return hashlib.sha1(self.path.name.encode()).hexdigest()[:8]


@dataclass
class Result:
    doc: Doc
    has_baseline: bool
    edit_signs: list[str] = field(default_factory=list)
    mismatches: list[str] = field(default_factory=list)

    @property
    def bank_match(self) -> bool:
        return not self.mismatches

    @property
    def flagged(self) -> bool:
        return bool(self.edit_signs) or not self.bank_match


def load_passwords(data_dir: Path) -> list[str]:
    path = data_dir / "passwords.txt"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


SCRAMBLED = "<scrambled>"


def readable(value: str) -> str:
    """Return the text, or SCRAMBLED if it is mostly non-ASCII bytes.

    Some banks write a short binary value into the producer field that differs
    in every file, so comparing the characters would flag their own genuine
    statements. We compare the field's kind (scrambled or readable) instead.
    """
    value = value.strip()
    if not value:
        return value
    plain = sum(32 <= ord(ch) < 127 for ch in value)
    return value if plain / len(value) >= 0.5 else SCRAMBLED


VERSION = re.compile(r"\s*(version\s*)?v?\d+(\.\d+)*([-.][0-9a-f]{6,})?", re.IGNORECASE)


def tool_name(value: str) -> str:
    """Drop version numbers, so a bank's routine software update still matches.

    Example: "ReportWriter Library version 4.1.2-ab12cd34" -> "ReportWriter Library".
    """
    value = readable(value)
    return value if value == SCRAMBLED else VERSION.sub("", value).strip()


def read_doc(path: Path, set_name: str, bank: str, passwords: list[str]) -> Doc:
    doc = Doc(path, set_name, bank)
    raw = path.read_bytes()
    doc.eof_count = raw.count(b"%%EOF")
    doc.xref_stream = bool(re.search(rb"/Type\s*/XRef", raw))
    doc.encrypted = b"/Encrypt" in raw

    try:
        pdf = fitz.open(path)
    except Exception as exc:  # corrupt or not a PDF
        doc.ok, doc.error = False, f"cannot open ({type(exc).__name__})"
        return doc

    with pdf:
        if pdf.needs_pass and not any(pdf.authenticate(pw) for pw in passwords):
            doc.ok, doc.error = False, "locked: add its password to passwords.txt"
            return doc

        meta = pdf.metadata or {}
        doc.producer = tool_name(meta.get("producer") or "")
        doc.creator = tool_name(meta.get("creator") or "")
        doc.version = (meta.get("format") or "").strip()
        created, modified = meta.get("creationDate") or "", meta.get("modDate") or ""
        doc.dates_differ = bool(created and modified and created != modified)

        xmp = pdf.get_xml_metadata() or ""
        doc.has_history = "xmpMM:History" in xmp or "stEvt:" in xmp
        doc.meta_text = f"{doc.producer} {doc.creator} {xmp}".lower()

        fonts: set[str] = set()
        copies: dict[str, set[str]] = {}
        sizes: set[str] = set()
        for page in pdf:
            sizes.add(f"{round(page.rect.width)}x{round(page.rect.height)}")
            doc.annots += sum(1 for _ in page.annots())
            for font in page.get_fonts(full=True):
                name = font[3] or font[4] or "unnamed"
                base = SUBSET_TAG.sub("", name)
                fonts.add(base)
                copies.setdefault(base, set()).add(name)
        doc.fonts = frozenset(fonts)
        doc.max_font_copies = max((len(v) for v in copies.values()), default=0)
        doc.page_sizes = frozenset(sizes)
    return doc


def check(doc: Doc, genuine_peers: list[Doc]) -> Result:
    """Compare one document with the genuine files of its bank."""
    if not genuine_peers:
        return Result(doc, has_baseline=False)

    result = Result(doc, has_baseline=True)
    peers = genuine_peers

    # Question 1: signs of editing, relative to what genuine files look like.
    if doc.eof_count > max(p.eof_count for p in peers):
        result.edit_signs.append("extra_saves")
    if doc.has_history and not any(p.has_history for p in peers):
        result.edit_signs.append("edit_history")
    if doc.annots > max(p.annots for p in peers):
        result.edit_signs.append("annotations")
    if doc.dates_differ and not any(p.dates_differ for p in peers):
        result.edit_signs.append("dates_differ")
    if doc.max_font_copies > max(p.max_font_copies for p in peers):
        result.edit_signs.append("extra_font_copy")
    peer_meta = " ".join(p.meta_text for p in peers)
    if any(h in doc.meta_text and h not in peer_meta for h in EDITOR_HINTS):
        result.edit_signs.append("editor_name")

    # Question 2: does it match the bank's usual way of making PDFs?
    if doc.producer not in {p.producer for p in peers}:
        result.mismatches.append("producer")
    if doc.creator not in {p.creator for p in peers}:
        result.mismatches.append("creator")
    if doc.version not in {p.version for p in peers}:
        result.mismatches.append("version")
    if doc.encrypted not in {p.encrypted for p in peers}:
        result.mismatches.append("password")
    if doc.xref_stream not in {p.xref_stream for p in peers}:
        result.mismatches.append("xref")
    if doc.fonts - set().union(*(p.fonts for p in peers)):
        result.mismatches.append("fonts")
    if doc.page_sizes - set().union(*(p.page_sizes for p in peers)):
        result.mismatches.append("page_size")
    return result


def collect(data_dir: Path, passwords: list[str]) -> list[Doc]:
    docs = []
    for set_name in SETS:
        for path in sorted((data_dir / set_name).glob("*/*.pdf")):
            docs.append(read_doc(path, set_name, path.parent.name, passwords))
    return docs


def pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.0f}%)" if whole else "0/0"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data-dir", type=Path, default=Path("data/private"))
    args = parser.parse_args()
    data_dir: Path = args.data_dir

    docs = collect(data_dir, load_passwords(data_dir))
    unreadable = [d for d in docs if not d.ok]
    docs = [d for d in docs if d.ok]
    genuine_by_bank: dict[str, list[Doc]] = {}
    for d in docs:
        if d.set_name == "genuine":
            genuine_by_bank.setdefault(d.bank, []).append(d)

    results = []
    for d in docs:
        peers = genuine_by_bank.get(d.bank, [])
        if d.set_name == "genuine":
            peers = [p for p in peers if p is not d]  # leave-one-out
        results.append(check(d, peers))

    scored = [r for r in results if r.has_baseline]
    by_set = {s: [r for r in scored if r.doc.set_name == s] for s in SETS}
    genuine, edited, rebuilt = by_set["genuine"], by_set["edited"], by_set["rebuilt"]

    print("\nDocTrace Rings: first go/no-go test")
    print("=" * 40)
    print(f"Banks with genuine files: {len(genuine_by_bank)}  "
          f"({', '.join(f'{b}: {len(v)}' for b, v in sorted(genuine_by_bank.items()))})")
    for d in unreadable:
        print(f"  skipped [{d.short_id}] {d.set_name}/{d.bank}: {d.error}")
    for r in results:
        if not r.has_baseline:
            print(f"  skipped [{r.doc.short_id}] {r.doc.set_name}/{r.doc.bank}: "
                  "needs at least 2 genuine files from this bank")

    if not genuine:
        print("\nNo data to score yet. Put at least 2 genuine PDFs per bank in "
              f"{data_dir / 'genuine'}/<bank>/, then run this again.")
        return

    caught_edits = sum(r.flagged for r in edited)
    caught_rebuilt = sum(not r.bank_match for r in rebuilt)
    false_alarms = sum(r.flagged for r in genuine)

    print("\nResults")
    print(f"  Edited copies caught:            {pct(caught_edits, len(edited))}"
          "   pass mark: 90% or more")
    print(f"  From-scratch fakes failing bank: {pct(caught_rebuilt, len(rebuilt))}"
          "   pass mark: 3 of 5 (60%) or more")
    print(f"  Genuine files wrongly flagged:   {pct(false_alarms, len(genuine))}"
          "   pass mark: 1 in 10 (10%) or fewer")

    # A removed password is an easy tell that judges may call trivial, so also
    # show what is caught without it.
    def caught_without_password(r: Result, bank_only: bool) -> bool:
        reasons = [c for c in r.mismatches if c != "password"]
        return bool(reasons) if bank_only else bool(reasons or r.edit_signs)

    print("  Without the password signal:")
    edits_np = sum(caught_without_password(r, False) for r in edited)
    fakes_np = sum(caught_without_password(r, True) for r in rebuilt)
    print(f"    edited copies caught:          {pct(edits_np, len(edited))}")
    print(f"    from-scratch fakes caught:     {pct(fakes_np, len(rebuilt))}")

    warnings = []
    if len(genuine) < 10 or len(genuine_by_bank) < 3:
        warnings.append("fewer than 10 genuine files or 3 banks")
    if len(edited) < 20:
        warnings.append("fewer than 20 edited copies")
    if len(rebuilt) < 5:
        warnings.append("fewer than 5 from-scratch fakes")

    edit_rate = caught_edits / len(edited) if edited else 0.0
    rebuilt_rate = caught_rebuilt / len(rebuilt) if rebuilt else 0.0
    false_rate = false_alarms / len(genuine) if genuine else 1.0
    if edit_rate >= 0.9 and rebuilt_rate >= 0.6 and false_rate <= 0.1:
        verdict = "PASS: go on to Part C"
    elif false_rate > 0.2 or rebuilt_rate < 0.2:
        verdict = "FAIL: switch to the backup plan (strategy section 10)"
    else:
        verdict = "BORDERLINE: look at the reasons below and decide together"
    print(f"\nVerdict: {verdict}")
    if warnings:
        print(f"Not enough data yet: {'; '.join(warnings)}. Treat the verdict as provisional.")

    def show_reasons(title: str, rows: list[Result]) -> None:
        counts = Counter(code for r in rows for code in r.edit_signs + r.mismatches)
        if not counts:
            return
        print(f"\n{title}")
        for code, n in counts.most_common():
            text = EDIT_SIGNS.get(code) or BANK_MISMATCH.get(code, code)
            print(f"  {n:>3}  {text}")

    show_reasons("What caught the edited copies", [r for r in edited if r.flagged])
    show_reasons("What caught the from-scratch fakes", [r for r in rebuilt if not r.bank_match])
    show_reasons("Why genuine files were wrongly flagged (fix these first)",
                 [r for r in genuine if r.flagged])

    missed = [r for r in edited if not r.flagged] + [r for r in rebuilt if r.bank_match]
    if missed:
        print("\nMissed (look these up in the results CSV):")
        for r in missed:
            print(f"  [{r.doc.short_id}] {r.doc.set_name}/{r.doc.bank}")

    out = data_dir / "results" / "go_nogo_results.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "file", "set", "bank", "edit_signs", "bank_match",
                         "flagged", "reasons"])
        for r in results:
            writer.writerow([
                r.doc.short_id, r.doc.path.name, r.doc.set_name, r.doc.bank,
                "yes" if r.edit_signs else "no",
                "n/a" if not r.has_baseline else ("yes" if r.bank_match else "no"),
                "yes" if r.flagged else "no",
                "; ".join(r.edit_signs + r.mismatches),
            ])
    print(f"\nPer-file results: {out}")


if __name__ == "__main__":
    main()
