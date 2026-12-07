"""Link loan applications into groups and rank the groups by how suspicious they are.

Applications are linked when they share:
  - a device,
  - a forgery kit (similar forgery DNA: the same editing tool, or two other specific traces),
  - an employer that few applicants name (large employers are too common to link on).
The loan agent (DSA) is not a link by itself, because one agent serves many honest
customers; instead, a group mostly sourced by one agent scores higher.

A group is scored on coordination (shared kit, devices, little-known employers, one
agent), scaled by how many of its documents carry warnings. Unrelated forgers who
happen to use the same popular tool share a kit but nothing else, so they stay low;
a family sharing a phone shares a device but has clean documents, so it stays low.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

import networkx as nx

from doctrace.rings.dna import minhash, similarity

KIT_SIMILARITY = 0.6
SMALL_EMPLOYER = 8
WARNING = 0.25  # a document whose suggested action is more than "continue"
SPECIFIC = ("tool:", "font:", "retyped:", "page:", "creator:")


@dataclass
class Application:
    app_id: str
    dsa: str
    employer: str
    device: str
    risk: float
    dna: set[str] = field(default_factory=set)


@dataclass
class Cluster:
    cid: int
    members: list[str]
    score: float
    parts: dict[str, float]
    shared: dict[str, list[str]]

    @property
    def size(self) -> int:
        return len(self.members)


def kit_link(dna_a: set[str], dna_b: set[str], sig_a: list[int], sig_b: list[int]
             ) -> str | None:
    """Label of the forgery kit two documents share, or None.

    Same editing tool, or two other specific traces in common, and similar DNA overall.
    Documents made with different tools never share a kit, even with a font in common.
    """
    spec_a = {t for t in dna_a if t.startswith(SPECIFIC)}
    spec_b = {t for t in dna_b if t.startswith(SPECIFIC)}
    if not spec_a or not spec_b:
        return None
    tools_a = {t for t in spec_a if t.startswith("tool:")}
    tools_b = {t for t in spec_b if t.startswith("tool:")}
    if tools_a and tools_b and not tools_a & tools_b:
        return None
    same_tool, common = tools_a & tools_b, spec_a & spec_b
    if (same_tool or len(common) >= 2) and similarity(sig_a, sig_b) >= KIT_SIMILARITY:
        return sorted(same_tool)[0] if same_tool else " + ".join(sorted(common)[:2])
    return None


def build_graph(apps: list[Application]) -> nx.Graph:
    g = nx.Graph()
    for a in apps:
        g.add_node(a.app_id, dsa=a.dsa, employer=a.employer, device=a.device, risk=a.risk,
                   dna=sorted(a.dna))

    def link(a: str, b: str, kind: str, value: str) -> None:
        if g.has_edge(a, b):
            g[a][b]["kinds"].add(kind)
            g[a][b]["values"].add(f"{kind}:{value}")
        else:
            g.add_edge(a, b, kinds={kind}, values={f"{kind}:{value}"})

    by_device: dict[str, list[str]] = {}
    by_employer: dict[str, list[str]] = {}
    for a in apps:
        by_device.setdefault(a.device, []).append(a.app_id)
        by_employer.setdefault(a.employer, []).append(a.app_id)
    for device, ids in by_device.items():
        for x, y in combinations(ids, 2):
            link(x, y, "device", device)
    for employer, ids in by_employer.items():
        if 2 <= len(ids) <= SMALL_EMPLOYER:
            for x, y in combinations(ids, 2):
                link(x, y, "employer", employer)

    sigs = {a.app_id: minhash(a.dna) for a in apps}
    marked = [a for a in apps if any(t.startswith(SPECIFIC) for t in a.dna)]
    for a, b in combinations(marked, 2):
        label = kit_link(a.dna, b.dna, sigs[a.app_id], sigs[b.app_id])
        if label:
            link(a.app_id, b.app_id, "kit", label)
    return g


def place(new: Application, apps: list[Application]
          ) -> tuple[Cluster | None, list[tuple[str, list[str]]]]:
    """Add one new application to the others: its group (if any) and its direct links."""
    g = build_graph([*apps, new])
    group = next((c for c in score_clusters(g) if new.app_id in c.members), None)
    links = [(other, sorted(g[new.app_id][other]["values"])) for other in g[new.app_id]]
    return group, sorted(links)


def score_clusters(g: nx.Graph) -> list[Cluster]:
    clusters = []
    for i, comp in enumerate(c for c in nx.connected_components(g) if len(c) >= 2):
        sub = g.subgraph(comp)
        members = sorted(comp)
        risks = [g.nodes[m]["risk"] for m in members]
        kinds = set().union(*(d["kinds"] for _, _, d in sub.edges(data=True)))
        values = set().union(*(d["values"] for _, _, d in sub.edges(data=True)))
        dsas = Counter(g.nodes[m]["dsa"] for m in members)
        top_dsa, top_n = dsas.most_common(1)[0]
        parts = {
            "shared_kit": 1.0 if "kit" in kinds else 0.0,
            "shared_device": 1.0 if "device" in kinds else 0.0,
            "small_employer": 1.0 if "employer" in kinds else 0.0,
            "one_agent": top_n / len(members) if top_n >= 3 else 0.0,
            "documents_with_warnings": sum(r >= WARNING for r in risks) / len(risks),
        }
        coordination = (0.35 * parts["shared_kit"] + 0.25 * parts["shared_device"]
                        + 0.2 * parts["small_employer"] + 0.2 * parts["one_agent"])
        score = coordination * (0.5 + 0.5 * parts["documents_with_warnings"])
        shared: dict[str, list[str]] = {}
        for v in sorted(values):
            kind, _, value = v.partition(":")
            shared.setdefault(kind, []).append(value)
        shared["agent"] = [f"{top_dsa} ({top_n} of {len(members)})"]
        clusters.append(Cluster(i, members, round(score, 3), parts, shared))
    clusters.sort(key=lambda c: (-c.score, -c.size))
    for rank, c in enumerate(clusters):
        c.cid = rank + 1
    return clusters


def explain(c: Cluster) -> str:
    bits = []
    if c.shared.get("kit"):
        bits.append(f"documents made with the same forgery kit ({', '.join(c.shared['kit'][:2])})")
    if c.shared.get("device"):
        bits.append(f"{len(c.shared['device'])} shared device(s)")
    if c.shared.get("employer"):
        bits.append(f"a little-known employer in common ({c.shared['employer'][0]})")
    risky = round(c.parts["documents_with_warnings"] * c.size)
    head = f"{c.size} applications, {risky} with document warnings"
    return f"{head}; linked by " + "; ".join(bits) + f"; agent {c.shared['agent'][0]}."
