"""Small fictional documents shared by the tests (fixed seed, built once per session)."""

from __future__ import annotations

import random
from datetime import date

import pytest

from bench.banks import BANKS, render_statement
from bench.people import make_account, make_person, render_payslip
from bench.tamper import KITS, edit_payslip, edit_statement
from doctrace.parse.pdf import parse_pdf
from doctrace.provenance.fingerprint import ProvenanceModel


@pytest.fixture(scope="session")
def docs(tmp_path_factory):
    d = tmp_path_factory.mktemp("bench")
    rng = random.Random(7)
    bank = BANKS["knb"]
    train = []
    for i in range(3):
        p = make_person(rng, f"T{i}")
        a = make_account(rng, bank, p, date(2026, 7, 1))
        render_statement(bank, a, d / f"train{i}.pdf", a.end)
        train.append(parse_pdf(d / f"train{i}.pdf"))
    person = make_person(rng, "P1")
    acct = make_account(rng, bank, person, date(2026, 7, 1))
    out = {"genuine": d / "genuine.pdf", "payslip": d / "payslip.pdf", "dir": d}
    render_statement(bank, acct, out["genuine"], acct.end)
    render_payslip(person, acct.start, out["payslip"])
    for name in ("quickedit", "clearedit", "silentfix"):
        out[name] = d / f"{name}.pdf"
        edit_statement(out["genuine"], out[name], KITS[name], rng, prefer_credit_x=480)
    for mode in ("net_only", "consistent"):
        out[f"payslip_{mode}"] = d / f"payslip_{mode}.pdf"
        edit_payslip(out["payslip"], out[f"payslip_{mode}"], mode, rng, person.salary())
    out["rebuilt"] = d / "rebuilt.pdf"
    fake = make_account(rng, bank, make_person(rng, "F1"), date(2026, 7, 1), sloppy_refs=True)
    render_statement(bank, fake, out["rebuilt"], fake.end, producer=KITS["stmtmaker"].producer,
                     creator="", font="helv", page_size=(612, 792), encryption=0)
    out["model"] = ProvenanceModel.train({"knb": train}, {"knb": bank.name})
    return out
