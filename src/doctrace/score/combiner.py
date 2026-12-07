"""Combine findings into one document risk score.

A transparent rule score instead of a trained model: each finding adds evidence,
weighted by how specific its check is, using a noisy-OR so that several weak
signals add up but never pass 1.0. Every point of risk traces back to a finding,
so the reasons shown to the reviewer are exact, not estimated.
"""

from __future__ import annotations

from dataclasses import dataclass

from doctrace.finding import Finding

# How much one finding from each check can move the score (before its own severity).
WEIGHTS = {
    "integrity.revision_change": 1.0,
    "integrity.hidden_text": 1.0,
    "integrity.running_balance": 0.95,
    "integrity.payslip_net": 0.95,
    "integrity.payslip_gross": 0.9,
    "integrity.payslip_total_deductions": 0.85,
    "integrity.font_mismatch": 0.8,
    "integrity.late_text": 0.8,
    "integrity.rewritten_rows": 0.8,
    "integrity.payslip_pf": 0.7,
    "integrity.payslip_pt": 0.7,
    "integrity.closing_balance": 0.7,
    "integrity.reference_format": 0.7,
    "integrity.ifsc_format": 0.7,
    "integrity.digit_grouping": 0.7,
    "integrity.date_order": 0.6,
    "integrity.date_period": 0.6,
    "integrity.font_copies": 0.5,
    "integrity.editor_metadata": 0.6,
    "integrity.revision_unreadable": 0.5,
    "integrity.dates": 0.4,
    "integrity.resave": 0.3,
    "provenance.producer": 0.7,
    "provenance.fonts": 0.7,
    "provenance.page_layout": 0.7,
    "provenance.creator": 0.5,
    "provenance.encryption": 0.5,
    "provenance.page_size": 0.5,
    "provenance.pdf_version": 0.4,
    "provenance.xref_stream": 0.4,
    "provenance.has_xmp": 0.3,
}
DEFAULT_WEIGHT = 0.5


@dataclass
class Score:
    risk: float
    reasons: list[tuple[Finding, float]]  # finding and its share of the risk, largest first


def combine(findings: list[Finding]) -> Score:
    # one contribution per check: repeated findings from the same check don't stack
    best: dict[str, Finding] = {}
    for f in findings:
        if f.check_id not in best or f.severity > best[f.check_id].severity:
            best[f.check_id] = f
    keep = 1.0
    parts = []
    for f in best.values():
        p = min(1.0, WEIGHTS.get(f.check_id, DEFAULT_WEIGHT) * f.severity)
        keep *= 1 - p
        parts.append((f, p))
    risk = 1 - keep
    total = sum(p for _, p in parts) or 1.0
    reasons = sorted(((f, risk * p / total) for f, p in parts), key=lambda x: -x[1])
    return Score(round(risk, 3), reasons)
