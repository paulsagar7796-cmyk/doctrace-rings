"""DocTrace Rings reviewer app.

    streamlit run app/streamlit_app.py

Runs fully offline. Uploaded files are processed in memory on this machine only.
Demo data comes from fictional banks (python -m bench.generate --seed 7).
"""

from __future__ import annotations

import csv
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

from doctrace.money import format_inr  # noqa: E402
from doctrace.parse.pdf import parse_pdf  # noqa: E402
from doctrace.parse.statement import parse_statement  # noqa: E402
from doctrace.pipeline import Report, analyze  # noqa: E402
from doctrace.provenance.fingerprint import ProvenanceModel  # noqa: E402
from doctrace.rings.graph import Application, build_graph, explain, score_clusters  # noqa: E402
from doctrace.router import EXPLAIN, LABELS, RING_HOLD, route  # noqa: E402

OUT = ROOT / "bench" / "out"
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
}

st.set_page_config(page_title="DocTrace Rings", page_icon="🔎", layout="wide")


# ---------------------------------------------------------------------------- data
@st.cache_resource
def load_model() -> ProvenanceModel | None:
    path = OUT / "model.json"
    return ProvenanceModel.load(path) if path.exists() else None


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
def show_report(rep: Report, data: bytes, password: str | None) -> None:
    if rep.score is None:
        return
    c1, c2, c3, c4 = st.columns([2.2, 1, 1, 1])
    c1.markdown(f"**Suggested action**<br>{badge(rep.action)}", unsafe_allow_html=True)
    c2.metric("Risk", f"{rep.risk:.2f}")
    c3.metric("Bank (from the document)", (load_model().banks.get(rep.bank, {}).get("display")
                                          if rep.bank and load_model() else "unknown"))
    c4.metric("Checked in", f"{rep.seconds:.2f}s")
    st.caption(EXPLAIN[rep.action] + " The reviewer decides; nothing is rejected automatically.")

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
                                   + ("  ⚠️" if p in marked else ""))
            boxes = [f.bbox for f in rep.findings if f.bbox and f.page == page_no]
            st.image(render_page(data, password, page_no, boxes),
                     caption="Red boxes show where the evidence is.", width="stretch")


def tab_document() -> None:
    model = load_model()
    st.markdown("Upload a bank statement or payslip PDF, or pick a sample from the fictional "
                "benchmark. Files are processed **in memory on this machine**; nothing is sent "
                "anywhere.")
    mode = st.radio("Source", ["Sample (fictional bank)", "Upload a PDF"], horizontal=True)
    data, name, password, pair = None, "", None, None
    if mode.startswith("Sample"):
        label = st.selectbox("Sample", list(SAMPLES))
        set_name, kind = SAMPLES[label]
        rows = [r for r in load_manifest() if r["set"] == set_name and r["split"] == "test"
                and (kind is None or r["kind"] == kind) and r["bank"] in ("knb", "")]
        row = rows[0]
        data, name = (OUT / row["file"]).read_bytes(), row["file"]
        if set_name.startswith("payslip"):
            pair = parse_statement(parse_pdf(OUT / row["pair"]))
        if set_name == "edited":
            st.caption(f"Answer key (hidden from the checks): page {int(row['page']) + 1}, "
                       f"{row['old']} → {row['new']}.")
    else:
        up = st.file_uploader("PDF", type=["pdf"])
        password = st.text_input("Password (if the file is locked)", type="password") or None
        statement_up = st.file_uploader("Optional: the applicant's bank statement, to check a "
                                        "payslip against", type=["pdf"], key="pair")
        if up is None:
            return
        data, name = up.getvalue(), up.name
        if statement_up is not None:
            pair = parse_statement(parse_pdf(statement_up.getvalue(),
                                             [password] if password else []))
    rep = analyze(data, model, passwords=[password] if password else [], statement=pair,
                  name=name)
    show_report(rep, data, password)


def tab_rings() -> None:
    stream, analysis = load_stream()
    apps = [Application(a["app_id"], a["dsa"], a["employer"], a["device"],
                        analysis[a["doc"]]["risk"], set(analysis[a["doc"]]["dna"]))
            for a in stream]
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
    st.plotly_chart(group_figure(c, apps), width="stretch")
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
                               hoverinfo="skip"))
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
    apps = [Application(a["app_id"], a["dsa"], a["employer"], a["device"],
                        analysis[a["doc"]]["risk"], set(analysis[a["doc"]]["dna"]))
            for a in stream]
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
                 width="stretch", height=520)
    st.caption("Simulated application stream. Ring membership can raise a clean-looking "
               "application to manual review or hold.")


def tab_results() -> None:
    path = OUT / "results.md"
    if not path.exists():
        st.warning("Run `python -m bench.evaluate` first.")
        return
    st.markdown(path.read_text())


# ---------------------------------------------------------------------------- page
st.title("🔎 DocTrace Rings")
st.markdown("Forensics for PDF bank statements and payslips in Indian lending: **is the file "
            "edited, did the claimed bank really make it, and is it part of a ring?** "
            f"Amounts shown Indian-style, e.g. {format_inr(123456)}.")
if load_model() is None:
    st.error("Demo data not found. Run `python -m bench.generate --seed 7` and "
             "`python -m bench.evaluate`, then reload.")
    st.stop()
t1, t2, t3, t4 = st.tabs(["Check a document", "Ring view", "Review queue", "Benchmark results"])
with t1:
    tab_document()
with t2:
    tab_rings()
with t3:
    tab_queue()
with t4:
    tab_results()
