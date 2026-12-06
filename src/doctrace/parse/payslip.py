"""Read label/amount pairs from a payslip (Basic, HRA, PF, Net Pay ...)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from doctrace.money import parse_amount
from doctrace.parse.pdf import ParsedDoc, Rect, rows

# canonical field -> label patterns (lower case)
FIELDS = {
    "basic": r"^basic",
    "hra": r"^(hra|house rent)",
    "special": r"^special",
    "conveyance": r"^conveyance",
    "gross": r"^(gross|total earnings)",
    "pf": r"^(pf|provident|epf)",
    "pt": r"^(professional tax|prof\.? tax|pt\b)",
    "tds": r"^(tds|income tax)",
    "total_deductions": r"^total deductions",
    "net": r"^net (pay|salary)",
}
EARNINGS = ("basic", "hra", "special", "conveyance")
DEDUCTIONS = ("pf", "pt", "tds")


@dataclass
class Payslip:
    values: dict[str, float] = field(default_factory=dict)
    boxes: dict[str, tuple[int, Rect]] = field(default_factory=dict)
    employer: str = ""
    month: str = ""

    @property
    def readable(self) -> bool:
        return {"gross", "net"} <= self.values.keys()


def is_payslip(pd: ParsedDoc) -> bool:
    t = pd.text().lower()
    return ("payslip" in t or "pay slip" in t or "salary slip" in t) and "net pay" in t


def parse_payslip(pd: ParsedDoc) -> Payslip:
    ps = Payslip()
    for p, words in enumerate(pd.words):
        for row in rows(words):
            text = " ".join(w.text for w in row)
            low = text.lower()
            if low.startswith("employer"):
                ps.employer = text.split(":", 1)[-1].strip()
            if low.startswith("pay period") or low.startswith("month"):
                ps.month = text.split(":", 1)[-1].strip()
            # a row may hold two label/amount pairs (earnings | deductions side by side)
            label: list[str] = []
            for w in row:
                value = parse_amount(w.text)
                if value is None:
                    label.append(w.text)
                    continue
                name = " ".join(label).lower().strip(" :")
                for key, pat in FIELDS.items():
                    if re.search(pat, name) and key not in ps.values:
                        ps.values[key] = value
                        ps.boxes[key] = (p, w.bbox)
                        break
                label = []
    return ps
