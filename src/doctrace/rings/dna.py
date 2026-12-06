"""Forgery DNA: the habits a forger's tools leave on a document.

DNA is built only from what *differs* from a genuine file: the editing tool's
name, fonts the bank never uses, how the edit was made, the size of retyped
text. Genuine documents therefore have empty DNA and are never linked by it.
Two applications whose documents share most of their DNA were probably made
with the same kit, even if they came through different agents.
"""

from __future__ import annotations

import hashlib

from doctrace.finding import Finding
from doctrace.parse.pdf import ParsedDoc
from doctrace.provenance.fingerprint import tool_name

NUM_PERM = 64
_MERSENNE = (1 << 61) - 1


def dna_tokens(pd: ParsedDoc, findings: list[Finding]) -> set[str]:
    tokens: set[str] = set()
    for f in findings:
        if f.severity < 0.3:
            continue
        ev = f.evidence
        if f.check_id == "provenance.producer":
            tokens.add(f"tool:{ev.get('observed')}")
        elif f.check_id == "provenance.creator":
            tokens.add(f"creator:{ev.get('observed')}")
        elif f.check_id == "provenance.fonts":
            tokens.update(f"font:{x}" for x in ev.get("new_fonts", []))
        elif f.check_id == "provenance.page_size":
            tokens.add(f"page:{ev.get('observed')}")
        elif f.check_id == "provenance.page_layout":
            tokens.add(f"layout:{ev.get('observed')}")
        elif f.check_id == "provenance.encryption":
            tokens.add(f"protection:{ev.get('observed')}")
        elif f.check_id == "integrity.font_mismatch":
            tokens.add(f"retyped:{ev.get('font')}:{ev.get('size')}")
        elif f.check_id == "integrity.editor_metadata":
            tokens.add(f"tool:{tool_name(str(ev.get('value')))}")
        elif f.check_id in ("integrity.hidden_text", "integrity.revision_change",
                            "integrity.running_balance", "integrity.reference_format",
                            "integrity.font_copies", "integrity.digit_grouping",
                            "integrity.late_text"):
            tokens.add(f"method:{f.check_id.split('.')[1]}")
    # an empty value ("no creator") is too common to identify a kit
    return {t for t in tokens if t.split(":", 1)[1] not in ("", "None", "none")}


def _h(token: str, seed: int) -> int:
    digest = hashlib.blake2b(f"{seed}:{token}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") % _MERSENNE


def minhash(tokens: set[str]) -> tuple[int, ...] | None:
    """A MinHash signature, so DNA can be compared quickly across many applications."""
    if not tokens:
        return None
    return tuple(min(_h(t, seed) for t in tokens) for seed in range(NUM_PERM))


def similarity(a: tuple[int, ...] | None, b: tuple[int, ...] | None) -> float:
    if a is None or b is None:
        return 0.0
    return sum(x == y for x, y in zip(a, b, strict=True)) / NUM_PERM
