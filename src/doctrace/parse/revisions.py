"""Recover earlier versions of a PDF that was saved incrementally.

Many editors append changes to the end of the file instead of rewriting it, so
the bytes up to each earlier %%EOF are still a complete, older PDF. Comparing
the words of each older version with the final one shows exactly what changed.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from doctrace.parse.pdf import ParsedDoc, Rect, Word, open_pdf


@dataclass
class Change:
    page: int
    old: str | None
    new: str | None
    bbox: Rect


@dataclass
class Revision:
    index: int  # 0 = first version
    end_offset: int
    opened: bool
    producer: str = ""
    changes: list[Change] = field(default_factory=list)


def _words(doc) -> list[list[Word]]:
    pages = []
    for i, page in enumerate(doc):
        pages.append(
            [Word(w[4], i, tuple(w[:4]), order=n) for n, w in enumerate(page.get_text("words"))]
        )
    return pages


def _key(w: Word) -> tuple:
    return (w.text, round(w.bbox[0]), round(w.bbox[1]))


def _overlaps(a: Rect, b: Rect) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def diff_pages(before: list[list[Word]], after: list[list[Word]]) -> list[Change]:
    """Words added or removed between two versions, paired by position where possible."""
    changes: list[Change] = []
    for p in range(max(len(before), len(after))):
        old = before[p] if p < len(before) else []
        new = after[p] if p < len(after) else []
        old_c, new_c = Counter(map(_key, old)), Counter(map(_key, new))
        removed = [w for w in old if (old_c - new_c)[_key(w)] > 0]
        added = [w for w in new if (new_c - old_c)[_key(w)] > 0]
        used: set[int] = set()
        for a in added:
            match = next(
                (i for i, r in enumerate(removed) if i not in used and _overlaps(a.bbox, r.bbox)),
                None,
            )
            if match is None:
                # overlay edit: the old word is still there, hidden under a box
                under = next((w for w in old if _overlaps(a.bbox, w.bbox)), None)
                changes.append(Change(p, under.text if under else None, a.text, a.bbox))
            else:
                used.add(match)
                changes.append(Change(p, removed[match].text, a.text, a.bbox))
        for i, r in enumerate(removed):
            if i not in used:
                changes.append(Change(p, r.text, None, r.bbox))
    return changes


def recover(pd: ParsedDoc) -> list[Revision]:
    """Every earlier version, with the words that differ from the final file."""
    if len(pd.eof_offsets) < 2 or not pd.ok:
        return []
    final_doc, _, _ = open_pdf(pd.data, [pd.password_used] if pd.password_used else [])
    if final_doc is None:
        return []
    with final_doc:
        final_words = _words(final_doc)
    out = []
    for i, end in enumerate(pd.eof_offsets[:-1]):
        doc, _, _ = open_pdf(pd.data[:end], [pd.password_used] if pd.password_used else [])
        if doc is None:
            out.append(Revision(i, end, opened=False))
            continue
        with doc:
            rev = Revision(i, end, opened=True, producer=(doc.metadata or {}).get("producer", ""))
            rev.changes = diff_pages(_words(doc), final_words)
        out.append(rev)
    return out
