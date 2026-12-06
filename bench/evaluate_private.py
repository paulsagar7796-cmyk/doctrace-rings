"""Run the full pipeline on the team's private documents in data/private/.

    python -m bench.evaluate_private

Prints counts and check names only: never document text, amounts, names or file
names. Genuine files are scored leave-one-out: each one is compared with a model
trained on the *other* genuine files of its bank. Nothing derived from real banks
is written outside data/private/.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from doctrace.parse.pdf import parse_pdf
from doctrace.pipeline import analyze
from doctrace.provenance.fingerprint import ProvenanceModel
from doctrace.router import route
from doctrace.score.combiner import combine

DATA = Path("data/private")


def short_id(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:8]


def passwords() -> list[str]:
    f = DATA / "passwords.txt"
    if not f.exists():
        return []
    return [x.strip() for x in f.read_text().splitlines() if x.strip() and not x.startswith("#")]


def main() -> None:
    pw = passwords()
    sets = {s: sorted((DATA / s).glob("*/*.pdf")) for s in ("genuine", "edited", "rebuilt")}
    genuine = {p: parse_pdf(p, pw) for p in sets["genuine"]}
    by_bank: dict[str, list[Path]] = {}
    for p in sets["genuine"]:
        by_bank.setdefault(p.parent.name, []).append(p)

    def model_without(exclude: Path | None) -> ProvenanceModel:
        return ProvenanceModel.train({b: [genuine[p] for p in ps if p != exclude]
                                      for b, ps in by_bank.items()})

    full = model_without(None)
    rows = []
    for set_name, paths in sets.items():
        for p in paths:
            model = model_without(p) if set_name == "genuine" else full
            rep = analyze(p, model, passwords=pw)
            # use the folder's bank: real statements are matched by folder, not by text
            if rep.parsed.ok:
                rep.findings = [f for f in rep.findings if f.layer != "provenance"]
                if p.parent.name in model.banks:
                    rep.findings += model.check(rep.parsed, p.parent.name)
                rep.score = combine(rep.findings)
                rep.action = route(rep.risk)
            rows.append((set_name, p.parent.name, short_id(p), rep))

    print("DocTrace Rings: full pipeline on the private set (real documents)")
    print("=" * 66)
    for set_name in ("genuine", "edited", "rebuilt"):
        rs = [r for r in rows if r[0] == set_name]
        if not rs:
            continue
        flagged = [r for r in rs if r[3].action != "continue"]
        print(f"\n{set_name}: {len(flagged)}/{len(rs)} flagged")
        for _s, bank, sid, rep in rs:
            checks = sorted({f.check_id for f in rep.findings if f.severity >= 0.2})
            rows_read = len(rep.statement.txns) if rep.statement else 0
            print(f"  [{sid}] {bank:5} risk {rep.risk:.2f} {rep.action:13} rows read {rows_read:4}"
                  f"  {', '.join(checks) or '-'}")
        reasons = Counter(f.check_id for *_, rep in rs for f in rep.findings
                          if f.severity >= 0.2)
        print("  checks that fired:", dict(reasons.most_common()))


if __name__ == "__main__":
    main()
