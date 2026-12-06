"""Payslip rules: the arithmetic, statutory deductions, and the match with the bank statement."""

from __future__ import annotations

import logging

from doctrace.finding import Finding
from doctrace.money import format_inr
from doctrace.parse.payslip import DEDUCTIONS, EARNINGS, Payslip
from doctrace.parse.statement import Statement

log = logging.getLogger(__name__)
PF_RATE, PF_CAP = 0.12, 1800.0
PT_MAX = 300.0  # professional tax is capped at Rs 2,500 a year; no month exceeds Rs 300


def _f(ps: Payslip, key: str, sev: float, msg: str, **ev) -> Finding:
    page, bbox = ps.boxes.get(key, (None, None))
    return Finding(f"integrity.payslip_{key}", "integrity", sev, msg, page, bbox, ev)


def arithmetic(ps: Payslip) -> list[Finding]:
    v = ps.values
    out = []
    earn = sum(v.get(k, 0) for k in EARNINGS)
    if abs(earn - v["gross"]) > 1:
        out.append(_f(ps, "gross", 0.85,
                      f"Gross earnings {format_inr(v['gross'])} don't equal the sum of the "
                      f"earnings lines {format_inr(earn)}.", shown=v["gross"], expected=earn))
    ded = sum(v.get(k, 0) for k in DEDUCTIONS)
    if "total_deductions" in v and abs(ded - v["total_deductions"]) > 1:
        out.append(_f(ps, "total_deductions", 0.8,
                      f"Total deductions {format_inr(v['total_deductions'])} don't equal the sum "
                      f"of the deduction lines {format_inr(ded)}.",
                      shown=v["total_deductions"], expected=ded))
    total_ded = v.get("total_deductions", ded)
    if abs(v["gross"] - total_ded - v["net"]) > 1:
        out.append(_f(ps, "net", 0.9,
                      f"Net pay {format_inr(v['net'])} doesn't equal gross "
                      f"{format_inr(v['gross'])} minus deductions {format_inr(total_ded)}.",
                      shown=v["net"], expected=v["gross"] - total_ded))
    return out


def statutory(ps: Payslip) -> list[Finding]:
    v = ps.values
    out = []
    if "basic" in v and "pf" in v and v["pf"] > 0:
        full, capped = round(v["basic"] * PF_RATE), PF_CAP
        if abs(v["pf"] - full) > 2 and abs(v["pf"] - capped) > 2:
            out.append(_f(ps, "pf", 0.6,
                          f"Provident Fund {format_inr(v['pf'])} is neither 12% of basic pay "
                          f"({format_inr(full)}) nor the usual {format_inr(capped)} cap.",
                          shown=v["pf"], basic=v["basic"]))
    if v.get("pt", 0) > PT_MAX:
        out.append(_f(ps, "pt", 0.6,
                      f"Professional tax {format_inr(v['pt'])} is above the monthly maximum of "
                      f"{format_inr(PT_MAX)}.", shown=v["pt"]))
    return out


def matches_statement(ps: Payslip, st: Statement) -> list[Finding]:
    """The net pay should arrive in the bank account as a salary credit."""
    if not st.readable or "net" not in ps.values:
        return []
    net = ps.values["net"]
    credits = [t for t in st.txns if t.credit is not None]
    if any(abs(t.credit - net) <= 1 for t in credits):
        return []
    salary = [t for t in credits if "salary" in t.narration.lower()]
    seen = ", ".join(format_inr(t.credit) for t in salary[:3]) or "none"
    return [_f(ps, "net", 0.8,
               f"The payslip's net pay {format_inr(net)} never arrives in the bank statement. "
               f"Salary credits in the statement: {seen}.", net=net,
               salary_credits=[t.credit for t in salary])]


def run(ps: Payslip, st: Statement | None = None) -> list[Finding]:
    if not ps.readable:
        log.info("payslip: gross or net pay not found, check skipped")
        return []
    out = arithmetic(ps) + statutory(ps)
    if st is not None:
        out += matches_statement(ps, st)
    return out
