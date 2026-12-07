"""Each check fires on a document it should catch and stays quiet on a genuine one."""

from __future__ import annotations

from doctrace.checks import balance, formats, payslip, structure
from doctrace.money import format_inr, parse_amount
from doctrace.parse.payslip import parse_payslip
from doctrace.parse.pdf import parse_pdf
from doctrace.parse.statement import parse_statement
from doctrace.pipeline import analyze


def ids(findings):
    return {f.check_id for f in findings}


def statement(path):
    pd = parse_pdf(path)
    return pd, parse_statement(pd)


def test_money_helpers():
    assert format_inr(1234567.5) == "₹12,34,567.50"
    assert parse_amount("1,23,456.00") == 123456.0
    assert parse_amount("2500.50") == 2500.5
    assert parse_amount("12-08-2026") is None


def test_statement_is_read(docs):
    _, st = statement(docs["genuine"])
    assert st.readable and st.opening_balance is not None and len(st.txns) > 20


def test_running_balance(docs):
    assert balance.run(statement(docs["genuine"])[1]) == []
    found = balance.run(statement(docs["clearedit"])[1])
    assert ids(found) == {"integrity.running_balance"} and found[0].bbox is not None


def test_revision_recovery(docs):
    assert structure.revisions(parse_pdf(docs["genuine"])) == []
    found = structure.revisions(parse_pdf(docs["quickedit"]))
    assert any(f.check_id == "integrity.revision_change" and f.evidence["old"] for f in found)


def test_hidden_text(docs):
    pd, st = statement(docs["genuine"])
    assert structure.hidden_text(pd, st) == []
    pd, st = statement(docs["quickedit"])
    assert ids(structure.hidden_text(pd, st)) == {"integrity.hidden_text"}


def test_editor_metadata(docs):
    assert structure.editor_metadata(parse_pdf(docs["genuine"])) == []
    assert structure.editor_metadata(parse_pdf(docs["clearedit"]))


def test_font_mismatch(docs):
    assert structure.typography(statement(docs["genuine"])[1]) == []
    assert ids(structure.typography(statement(docs["quickedit"])[1])) == {
        "integrity.font_mismatch"}


def test_reference_formats(docs):
    assert formats.references(statement(docs["genuine"])[1]) == []
    assert formats.references(statement(docs["rebuilt"])[1])


def test_provenance(docs):
    model = docs["model"]
    assert model.check(parse_pdf(docs["genuine"])) == []
    rebuilt = ids(model.check(parse_pdf(docs["rebuilt"])))
    assert {"provenance.producer", "provenance.fonts"} <= rebuilt
    # a careful edit fixes the arithmetic but still changes how the pages are built
    assert "provenance.page_layout" in ids(model.check(parse_pdf(docs["silentfix"])))


def test_payslip_rules(docs):
    st = statement(docs["genuine"])[1]
    assert payslip.run(parse_payslip(parse_pdf(docs["payslip"])), st) == []
    net_only = payslip.run(parse_payslip(parse_pdf(docs["payslip_net_only"])), st)
    assert "integrity.payslip_net" in ids(net_only)
    consistent = payslip.run(parse_payslip(parse_pdf(docs["payslip_consistent"])), st)
    assert "integrity.payslip_pf" in ids(consistent)  # PF no longer 12% of the new basic


def test_pipeline_actions(docs):
    model = docs["model"]
    assert analyze(docs["genuine"], model).action == "continue"
    for name in ("quickedit", "clearedit", "rebuilt"):
        assert analyze(docs[name], model).action in ("manual_review", "hold")
    assert analyze(docs["silentfix"], model).action != "continue"


def test_unreadable_never_crashes(docs):
    bad = docs["dir"] / "broken.pdf"
    bad.write_bytes(b"%PDF-1.4 not really a pdf")
    rep = analyze(bad, docs["model"])
    assert rep.kind == "unreadable" and rep.findings


def test_bank_name_matches_whole_words_only():
    from doctrace.parse.pdf import ParsedDoc, Word
    from doctrace.provenance.fingerprint import ProvenanceModel

    model = ProvenanceModel({"xkb": {"display": "KNB", "ifsc_prefixes": []}})

    def doc(text: str) -> ParsedDoc:
        words = [Word(t, 0, None) for t in text.split()]
        return ParsedDoc("x.pdf", b"", page_count=1, words=[words])

    assert model.claimed_bank(doc("Statement from KNB Mumbai")) == "xkb"
    assert model.claimed_bank(doc("Transfer ref XKNB0001234")) is None


def test_rewritten_rows(docs):
    def ids_for(name):
        pd = parse_pdf(docs[name])
        return {f.check_id for f in structure.rewritten_rows(pd, parse_statement(pd))}

    assert "integrity.rewritten_rows" not in ids_for("genuine")
    assert "integrity.rewritten_rows" in ids_for("silentfix")


def test_amounts_negative_and_one_decimal():
    assert parse_amount("-310.00") == -310.0
    assert parse_amount("1500.5") == 1500.5
    assert parse_amount("-") is None
