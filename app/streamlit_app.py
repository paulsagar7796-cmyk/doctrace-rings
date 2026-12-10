"""FraudLensDoc reviewer app.

    streamlit run app/streamlit_app.py

Runs fully offline. Uploaded files are processed in memory on this machine only.
Demo data comes from fictional banks (python -m bench.generate --seed 7).
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import pymupdf
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from doctrace.export import STATUS_LABELS, status, summary_row, to_record  # noqa: E402
from doctrace.money import format_inr  # noqa: E402
from doctrace.parse.pdf import parse_pdf  # noqa: E402
from doctrace.parse.statement import parse_statement  # noqa: E402
from doctrace.pipeline import Report, analyze  # noqa: E402
from doctrace.provenance.fingerprint import ProvenanceModel  # noqa: E402
from doctrace.rings.graph import (  # noqa: E402
    Application,
    build_graph,
    explain,
    place,
    score_clusters,
)
from doctrace.router import EXPLAIN, LABELS, RING_HOLD, route  # noqa: E402

OUT = ROOT / "bench" / "out"
# Fingerprints of real banks, made by `python -m bench.evaluate_private --save-model`.
# Git-ignored; never published. Used only when present on this machine.
PRIVATE_MODEL = ROOT / "data" / "private" / "model.json"
ICONS = {"continue": "🟢", "aa_step_up": "🟠", "manual_review": "🔴", "hold": "🟣",
         "locked": "🔒", "unreadable": "⚠️", "no_text": "⚪"}
COLOURS = {"continue": "#2e7d32", "aa_step_up": "#b26a00", "manual_review": "#c62828",
           "hold": "#6a1b9a"}
ORDER = {"hold": 0, "manual_review": 1, "aa_step_up": 2, "continue": 3}
SAMPLES = {
    "Genuine statement (Kaveri National Bank)": ("genuine", None),
    "Edited: white box over an amount, new amount typed on top": ("edited", "overlay"),
    "Edited: amount removed and retyped, file rewritten": ("edited", "redact"),
    "Edited carefully: amount AND every later balance fixed": ("edited", "careful"),
    "Rebuilt from scratch with a fake-statement tool": ("rebuilt", None),
    "Payslip with net pay raised (checked against its statement)": ("payslip_edited", "net_only"),
    "A statement from a forgery ring (looks clean on its own)": ("ring", None),
}

st.set_page_config(page_title="FraudLensDoc", page_icon="🔎", layout="wide")


@st.cache_resource(show_spinner=False)
def ensure_demo_data() -> None:
    """Build the fictional-bank demo data once per server if it's missing (fresh cloud host)."""
    if (OUT / "analysis.json").exists():
        return
    import subprocess

    with st.spinner("First start: generating the fictional-bank demo data (about 2 minutes)…"):
        # Separate processes: the benchmark uses a process pool, which can't start inside Streamlit.
        if not (OUT / "manifest.csv").exists():
            subprocess.run(
                [sys.executable, "-m", "bench.generate", "--seed", "7"], cwd=ROOT, check=True
            )
        subprocess.run([sys.executable, "-m", "bench.evaluate"], cwd=ROOT, check=True)


ensure_demo_data()


# ---------------------------------------------------------------------------- data
@st.cache_resource
def load_model() -> ProvenanceModel | None:
    """Fictional-bank fingerprints, plus private real-bank ones if this machine has them."""
    banks: dict = {}
    for path in (OUT / "model.json", PRIVATE_MODEL):
        if path.exists():
            banks.update(ProvenanceModel.load(path).banks)
    return ProvenanceModel(banks) if banks else None


@st.cache_resource
def stream_apps() -> list[Application]:
    """The simulated stream of earlier applications, with each document's risk and DNA."""
    stream, analysis = load_stream()
    return [Application(a["app_id"], a["dsa"], a["employer"], a["device"],
                        analysis[a["doc"]]["risk"], set(analysis[a["doc"]]["dna"]))
            for a in stream]


def demo_ready() -> bool:
    if (OUT / "model.json").exists():
        return True
    st.warning("Demo data not found. Run `python -m bench.generate --seed 7` and "
               "`python -m bench.evaluate`, then reload.")
    return False


def bank_names() -> dict[str, str]:
    model = load_model()
    return {k: b["display"] for k, b in model.banks.items()} if model else {}


@st.cache_data
def load_manifest() -> list[dict]:
    return list(csv.DictReader(open(OUT / "manifest.csv")))


@st.cache_data
def load_stream() -> tuple[list[dict], dict]:
    stream = list(csv.DictReader(open(OUT / "stream.csv")))
    analysis_path = OUT / "analysis.json"
    if not analysis_path.exists():
        from bench import evaluate
        evaluate.main()
    return stream, json.loads(analysis_path.read_text())


def badge(action: str, big: bool = True) -> str:
    size = "1.15rem" if big else "0.85rem"
    return (f"<span style='background:{COLOURS[action]};color:white;padding:4px 12px;"
            f"border-radius:12px;font-size:{size};font-weight:600'>{LABELS[action]}</span>")


def render_page(data: bytes, password: str | None, page_no: int, boxes: list) -> bytes:
    doc = pymupdf.open(stream=data, filetype="pdf")
    if doc.needs_pass and password:
        doc.authenticate(password)
    page = doc[page_no]
    for bbox in boxes:
        r = pymupdf.Rect(bbox) + (-3, -2, 3, 2)
        page.draw_rect(r, color=(0.85, 0, 0), width=1.6, overlay=True)
    png = page.get_pixmap(dpi=130).tobytes("png")
    doc.close()
    return png


# ---------------------------------------------------------------------------- views
def show_report(rep: Report, data: bytes, password: str | None, key: str) -> None:
    if rep.score is None:
        return
    c1, c2, c3, c4 = st.columns([1.6, 0.8, 1.6, 0.8])
    c1.markdown(f"**Suggested action**<br>{badge(rep.action)}", unsafe_allow_html=True)
    c2.metric("Risk", f"{rep.risk:.2f}")
    c3.metric("Bank", bank_names().get(rep.bank or "", "not recognised"))
    c4.metric("Checked in", f"{rep.seconds:.2f}s")
    st.caption(EXPLAIN[rep.action] + " The reviewer decides; nothing is rejected automatically.")
    if rep.kind == "statement" and rep.bank is None:
        st.info("The bank wasn't recognised, so the check that the bank's own system made this "
                "file was skipped. The other checks still ran. If you know the bank, choose it "
                "above.")

    left, right = st.columns([1.05, 1])
    with left:
        st.subheader("Why")
        if not rep.findings:
            st.success("No warning signs found.")
        for f, share in rep.score.reasons:
            if f.severity < 0.05:
                continue
            icon = {"integrity": "🧾", "provenance": "🏦", "ring": "🕸️"}[f.layer]
            where = f" · page {f.page + 1}" if f.page is not None else ""
            st.markdown(f"{icon} **{f.message}**  \n"
                        f"<span style='color:#666;font-size:0.8rem'>{f.check_id}{where} · "
                        f"adds {share:.2f} to the risk</span>", unsafe_allow_html=True)
        if rep.dna:
            st.markdown("**Forgery DNA** (traces that link this document to others made the "
                        "same way): " + ", ".join(f"`{t}`" for t in sorted(rep.dna)))
    with right:
        if rep.parsed.ok and rep.parsed.page_count:
            marked = sorted({f.page for f in rep.findings if f.bbox and f.page is not None})
            options = list(range(rep.parsed.page_count))
            default = marked[0] if marked else 0
            page_no = st.selectbox("Page", options, index=options.index(default),
                                   format_func=lambda p: f"Page {p + 1}"
                                   + ("  ⚠️" if p in marked else ""), key=f"page_{key}")
            boxes = [f.bbox for f in rep.findings if f.bbox and f.page == page_no]
            st.image(render_page(data, password, page_no, boxes),
                     caption="Red boxes show where the evidence is.", width="stretch")


def ring_panel(rep: Report, key: str, details: dict[str, str] | None = None) -> None:
    """Where this document would sit among earlier applications."""
    st.subheader("Compare with earlier applications")
    if not (OUT / "stream.csv").exists() or rep.score is None:
        st.caption("No earlier applications on this machine.")
        return
    apps = stream_apps()
    st.caption(f"Earlier applications: the simulated stream of {len(apps)} fictional loan "
               "applications. Add this application's details to check shared agents, "
               "employers and devices too; the forgery kit is compared either way.")
    c1, c2, c3 = st.columns(3)
    d = details or {}
    dsa = c1.text_input("Loan agent (DSA) code", d.get("dsa", ""), key=f"dsa_{key}",
                        placeholder="e.g. DSA-07")
    employer = c2.text_input("Employer", d.get("employer", ""), key=f"emp_{key}")
    device = c3.text_input("Device ID", d.get("device", ""), key=f"dev_{key}")
    new = Application("THIS-UPLOAD", dsa.strip() or "(new agent)",
                      employer.strip() or "(new employer)", device.strip() or "(new device)",
                      rep.risk, set(rep.dna))
    group, links = place(new, apps)
    if not links:
        st.success("No links to earlier applications: no shared forgery kit, device or "
                   "little-known employer.")
        return
    by_id = {a.app_id: a for a in apps}
    kinds = {"kit": "same forgery kit", "device": "same device", "employer": "same employer"}
    rows = [{"Application": other,
             "Shared": "; ".join(f"{kinds[v.split(':', 1)[0]]} ({v.split(':', 1)[1]})"
                                 for v in values),
             "Their suggested action": LABELS[route(by_id[other].risk)]}
            for other, values in links]
    st.markdown(f"Linked directly to **{len(links)}** earlier application(s):")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch",
                 height=min(300, 38 + 35 * len(rows)))
    if group is None:
        return
    before, after = route(rep.risk), route(rep.risk, group.score)
    line = (f"Together they form a group of **{group.size}** with ring score "
            f"**{group.score:.2f}**: {explain(group)}")
    if group.score >= RING_HOLD:
        st.error(line + (f" On its own this file would be '{LABELS[before]}'; as part of this "
                         f"group the suggested action is **{LABELS[after]}**."
                         if after != before else ""))
    else:
        st.info(line + f" That's below the {RING_HOLD} line, so the group alone doesn't "
                       "change the suggested action.")
    st.plotly_chart(group_figure(group, [*apps, new]), width="stretch", key=f"fig_{key}")


def tab_upload() -> None:
    model = load_model()
    st.subheader("Upload bank statements")
    st.markdown("Drop in one or more PDF bank statements; payslips work too. Each file gets a "
                "suggested action, the reasons in plain English, and red boxes on the page "
                "where the evidence is. Files are checked **in memory on this computer**: "
                "nothing is sent over the internet or saved.")
    files = st.file_uploader("Bank statement PDFs", type=["pdf"], accept_multiple_files=True)
    c1, c2 = st.columns(2)
    pw_text = c1.text_input(
        "Password, if the PDFs are locked", type="password",
        help="Banks often lock e-statements with a password. Separate several with commas.")
    names = bank_names()
    choice = c2.selectbox("Bank the applicant says it's from",
                          ["Read it from the document", *names.values()],
                          help="Used to compare the file with that bank's genuine statements.")
    claimed = next((k for k, v in names.items() if v == choice), None)
    if model is None:
        st.caption("No bank fingerprints on this machine, so only the integrity checks run.")
    if not files:
        st.info("No file yet. To try it first, open the **Sample documents** tab.")
        return

    passwords = tuple(p.strip() for p in pw_text.split(",") if p.strip())
    cache = st.session_state.setdefault("reports", {})
    fresh: dict = {}

    def check(data: bytes, name: str, pair=None, pair_id: str = "") -> Report:
        key = (hashlib.sha1(data).hexdigest(), name, passwords, claimed, pair_id)
        if key not in cache:
            cache[key] = analyze(data, model, passwords=list(passwords), statement=pair,
                                 name=name, bank=claimed)
        fresh[key] = cache[key]
        return cache[key]

    with st.spinner(f"Checking {len(files)} file(s)..."):
        reports = [check(f.getvalue(), f.name) for f in files]
        # A payslip is checked against a bank statement uploaded with it.
        statements = [r for r in reports if r.kind == "statement" and r.statement]
        if statements:
            pair = statements[0]
            reports = [check(f.getvalue(), f.name, pair.statement, pair.name)
                       if r.kind == "payslip" else r for f, r in zip(files, reports, strict=True)]
    st.session_state["reports"] = fresh  # forget files that were removed

    by_status = [status(r) for r in reports]
    if any(s == "locked" for s in by_status):
        st.warning("Some files are locked. Enter the password above to check them.")
    if any(r.kind == "payslip" for r in reports) and statements:
        st.caption(f"Payslips were checked against {statements[0].name}.")

    rows = [summary_row(r, names) for r in reports]
    for row, s in zip(rows, by_status, strict=True):
        row["Suggested action"] = f"{ICONS[s]} {row['Suggested action']}"
    df = pd.DataFrame(rows)
    if len(reports) > 1:
        cols = st.columns(4)
        for col, key in zip(cols, ["hold", "manual_review", "aa_step_up", "continue"],
                            strict=True):
            col.markdown(f"{badge(key, False)}<br><b style='font-size:1.6rem'>"
                         f"{by_status.count(key)}</b>", unsafe_allow_html=True)
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Risk": st.column_config.ProgressColumn(
                     "Risk", min_value=0.0, max_value=1.0, format="%.2f")})
    st.download_button("Download summary (CSV)", df.to_csv(index=False).encode(),
                       "doctrace_summary.csv", "text/csv")

    st.divider()
    order = sorted(range(len(reports)), key=lambda i: -reports[i].risk)
    pick = st.selectbox("Open a file", order, format_func=lambda i: f"{rows[i]['File']}  ·  "
                        f"{rows[i]['Suggested action']}")
    rep = reports[pick]
    s = status(rep)
    if s in ("locked", "unreadable", "no_text"):
        st.warning(f"{ICONS[s]} {STATUS_LABELS[s]}. " + rep.findings[0].message)
        return
    show_report(rep, rep.parsed.data, rep.parsed.password_used, f"upload_{pick}")
    st.download_button("Download this file's findings (JSON)",
                       json.dumps(to_record(rep, names), indent=2, ensure_ascii=False),
                       f"{Path(rep.name).stem}_findings.json", "application/json")
    st.divider()
    ring_panel(rep, f"upload_{pick}")


def tab_document() -> None:
    if not demo_ready():
        return
    st.markdown("Documents from the fictional benchmark banks, with the answer key shown.")
    label = st.selectbox("Sample", list(SAMPLES))
    set_name, kind = SAMPLES[label]
    pair, details = None, None
    if set_name == "ring":
        stream, _ = load_stream()
        # a clean-looking member of the first ring, shown without its own application
        app = next(a for a in stream if a["truth"] == "ring-clean")
        row = {"file": app["doc"]}
        details = {k: app[k] for k in ("dsa", "employer", "device")}
        st.caption(f"Answer key: this is a member of simulated {app['ring']}. Its own document "
                   "looks clean; the application details below (filled in from its form) "
                   "link it to the ring.")
    else:
        row = next(r for r in load_manifest() if r["set"] == set_name and r["split"] == "test"
                   and (kind is None or r["kind"] == kind) and r["bank"] in ("knb", ""))
        if set_name.startswith("payslip"):
            pair = parse_statement(parse_pdf(OUT / row["pair"]))
    if set_name == "edited":
        st.caption(f"Answer key (hidden from the checks): page {int(row['page']) + 1}, "
                   f"{row['old']} → {row['new']}.")
    data = (OUT / row["file"]).read_bytes()
    rep = analyze(data, load_model(), statement=pair, name=row["file"])
    show_report(rep, data, None, "sample")
    st.divider()
    ring_panel(rep, f"sample_{label}", details)


def tab_rings() -> None:
    apps = stream_apps()
    g = build_graph(apps)
    clusters = score_clusters(g)
    st.markdown(f"**{len(apps)} loan applications** from a simulated stream (fictional people, "
                "agents and employers). Applications are linked by shared **devices**, shared "
                "**forgery kits** (DNA) and **little-known employers**. Groups are ranked by "
                f"coordination; groups scoring **{RING_HOLD}+** go on hold.")
    table = pd.DataFrame([{
        "Rank": c.cid, "Score": c.score, "Applications": c.size,
        "Flagged": "🚩" if c.score >= RING_HOLD else "", "Why": explain(c)} for c in clusters[:12]])
    st.dataframe(table, hide_index=True, width="stretch")
    choice = st.selectbox("Show group", [c.cid for c in clusters[:12]],
                          format_func=lambda i: f"#{i} (score {clusters[i - 1].score:.2f})")
    c = clusters[choice - 1]
    st.plotly_chart(group_figure(c, apps), width="stretch", key="fig_rings")
    family = next((cl for cl in clusters if cl.parts["shared_device"] and
                   cl.parts["documents_with_warnings"] == 0 and cl.size >= 3), None)
    if family:
        st.info(f"Group #{family.cid} is {family.size} applications sharing one phone with clean "
                f"documents (a family). It scores {family.score:.2f}, below the {RING_HOLD} "
                "line: sharing a device alone doesn't make a ring.")


def group_figure(c, apps: list[Application]) -> go.Figure:
    by_id = {a.app_id: a for a in apps}
    h = nx.Graph()
    for m in c.members:
        a = by_id[m]
        h.add_node(m, kind="app", action=route(a.risk))
        h.add_edge(m, f"Agent {a.dsa}")
        h.add_edge(m, f"Device {a.device[-4:]}")
        h.add_edge(m, f"Employer {a.employer}")
        for t in a.dna:
            if t.startswith("tool:"):
                h.add_edge(m, f"Kit {t[5:]}")
    # keep entity nodes that connect at least two applications (or the only agent)
    for n in [n for n in h if h.nodes[n].get("kind") != "app"]:
        if h.degree(n) < 2:
            h.remove_node(n)
    pos = nx.spring_layout(h, seed=7, k=0.9)
    ex, ey = [], []
    for u, v in h.edges():
        ex += [pos[u][0], pos[v][0], None]
        ey += [pos[u][1], pos[v][1], None]
    fig = go.Figure(go.Scatter(x=ex, y=ey, mode="lines", line={"color": "#bbb", "width": 1},
                               showlegend=False, hoverinfo="skip"))
    apps_n = [n for n in h if h.nodes[n].get("kind") == "app"]
    ents = [n for n in h if h.nodes[n].get("kind") != "app"]
    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in apps_n], y=[pos[n][1] for n in apps_n], mode="markers+text",
        text=apps_n, textposition="bottom center",
        marker={"size": 18, "color": [COLOURS[h.nodes[n]["action"]] for n in apps_n]},
        hovertext=[f"{n}: {LABELS[h.nodes[n]['action']]} (document risk "
                   f"{by_id[n].risk:.2f})" for n in apps_n], hoverinfo="text", name="Applications"))
    fig.add_trace(go.Scatter(
        x=[pos[n][0] for n in ents], y=[pos[n][1] for n in ents], mode="markers+text",
        text=ents, textposition="top center", marker={"size": 12, "symbol": "diamond",
                                                       "color": "#455a64"},
        hoverinfo="text", name="Shared agent / device / employer / kit"))
    fig.update_layout(height=520, showlegend=True, margin={"l": 0, "r": 0, "t": 10, "b": 0},
                      xaxis={"visible": False}, yaxis={"visible": False},
                      plot_bgcolor="white", legend={"orientation": "h"})
    return fig


def tab_queue() -> None:
    stream, analysis = load_stream()
    apps = stream_apps()
    clusters = score_clusters(build_graph(apps))
    ring_of = {m: c for c in clusters for m in c.members}
    rows = []
    for a, s in zip(apps, stream, strict=True):
        c = ring_of.get(a.app_id)
        action = route(a.risk, c.score if c else None)
        top = max(analysis[s["doc"]]["findings"], key=lambda f: f["severity"], default=None)
        rows.append({"Application": a.app_id, "Suggested action": LABELS[action],
                     "_order": ORDER[action], "Document risk": round(a.risk, 2),
                     "Group": f"#{c.cid} ({c.score:.2f})" if c and c.score >= RING_HOLD else "",
                     "Agent": a.dsa, "Employer": a.employer,
                     "Main reason": top["message"] if top and top["severity"] >= 0.2 else ""})
    df = pd.DataFrame(rows).sort_values(["_order", "Document risk"], ascending=[True, False])
    counts = df["Suggested action"].value_counts()
    cols = st.columns(4)
    for col, key in zip(cols, ["hold", "manual_review", "aa_step_up", "continue"], strict=True):
        col.markdown(f"{badge(key, False)}<br><b style='font-size:1.6rem'>"
                     f"{counts.get(LABELS[key], 0)}</b>", unsafe_allow_html=True)
    pick = st.multiselect("Show", list(LABELS.values()), default=list(LABELS.values())[1:])
    st.dataframe(df[df["Suggested action"].isin(pick)].drop(columns="_order"), hide_index=True,
                 width="stretch", height=520,
                 column_config={"Document risk": st.column_config.ProgressColumn(
                     "Document risk", min_value=0.0, max_value=1.0, format="%.2f")})
    st.caption("Simulated application stream. Ring membership can raise a clean-looking "
               "application to manual review or hold.")


def tab_results() -> None:
    path = OUT / "results.md"
    if not path.exists():
        st.warning("Run `python -m bench.evaluate` first.")
        return
    st.markdown(path.read_text())


# ---------------------------------------------------------------------------- page
st.title("🔎 FraudLensDoc")
st.markdown("Forensics for PDF bank statements and payslips in Indian lending: **is the file "
            "edited, did the claimed bank really make it, and is it part of a ring?** "
            f"Amounts shown Indian-style, e.g. {format_inr(123456)}.")
tabs = st.tabs(["Upload statements", "Sample documents", "Ring view", "Review queue",
               "Benchmark results"])
with tabs[0]:
    tab_upload()
with tabs[1]:
    tab_document()
with tabs[2]:
    if demo_ready():
        tab_rings()
with tabs[3]:
    if demo_ready():
        tab_queue()
with tabs[4]:
    tab_results()
