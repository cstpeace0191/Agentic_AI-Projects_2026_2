"""Plotly figures for the WorkMem app, styled to match the theme."""
from __future__ import annotations

import plotly.graph_objects as go

from bench import BASELINE, LEARNED
from store import SCOPE_LABELS, VALID_CONTEXTS

FONT = "Poppins, sans-serif"
OUTCOME_COLORS = {
    "Kept": "#8E3FA8",
    "To review": "#D9C1DE",
    "Dropped": "#F2945F",
    "Filtered at write": "#F3C97A",
}
SCOPE_COLORS = {"manager": "#8E3FA8", "report": "#F2945F", "client": "#F3C97A"}


def _style(fig: go.Figure, height: int, title: str | None = None) -> go.Figure:
    fig.update_layout(
        height=height,
        title=dict(text=title, font=dict(size=14, color="#2B1B33"), x=0, xanchor="left") if title else None,
        margin=dict(l=8, r=8, t=56 if title else 24, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color="#4A3552", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None, font=dict(size=12)),
        hoverlabel=dict(font_family=FONT, bgcolor="#FFFFFF"),
    )
    fig.update_xaxes(showgrid=False, linecolor="#D9C9D6", tickfont=dict(color="#6E5E75"))
    fig.update_yaxes(gridcolor="#EFE5EC", zeroline=False, tickfont=dict(color="#8A7A90"))
    return fig


def outcomes_by_scope(state: dict) -> go.Figure:
    """Every candidate fact per scope: kept, to review, dropped (all stored) and filtered at write."""
    labels = [SCOPE_LABELS[c] for c in VALID_CONTEXTS]
    counts = {k: [] for k in OUTCOME_COLORS}
    for c in VALID_CONTEXTS:
        mems = [m for m in state["memories"] if m["context"] == c]
        counts["Kept"].append(sum(m["status"] == "approve" for m in mems))
        counts["To review"].append(sum(m["status"] == "unreviewed" for m in mems))
        counts["Dropped"].append(sum(m["status"] == "reject" for m in mems))
        counts["Filtered at write"].append(sum(f["context"] == c for f in state["filtered"]))
    fig = go.Figure()
    for name, values in counts.items():
        fig.add_bar(
            name=name, x=labels, y=values, marker_color=OUTCOME_COLORS[name],
            text=[v if v else "" for v in values], textposition="inside",
            textfont=dict(color="#2B1B33" if name in ("To review", "Filtered at write") else "#FFFFFF"),
            hovertemplate=f"{name}: %{{y}}<extra>%{{x}}</extra>",
        )
    fig.update_layout(barmode="stack", bargap=0.45, uniformtext=dict(minsize=11, mode="hide"), legend_traceorder="normal")
    return _style(fig, 340, "Candidate facts by outcome")


def write_selectivity(state: dict, scope: str) -> go.Figure | None:
    saved = sum(m["context"] == scope for m in state["memories"])
    dropped = sum(f["context"] == scope for f in state["filtered"])
    if saved + dropped == 0:
        return None
    fig = go.Figure(
        go.Pie(
            labels=["Saved", "Filtered at write"], values=[saved, dropped], hole=0.62, sort=False,
            marker=dict(colors=["#8E3FA8", "#F3C97A"], line=dict(color="#FFFFFF", width=2)),
            textinfo="label+percent", textposition="outside", textfont=dict(size=12),
            hovertemplate="%{label}: %{value}<extra></extra>",
        )
    )
    fig.add_annotation(
        text=f"<b>{saved + dropped}</b><br><span style='font-size:11px;color:#7A6A80'>candidates</span>",
        showarrow=False, font=dict(size=22, color="#2B1B33", family=FONT),
    )
    fig.update_layout(showlegend=False)
    return _style(fig, 340, f"Write selectivity · {SCOPE_LABELS[scope]}")


def memory_growth(state: dict) -> go.Figure | None:
    mems = sorted(state["memories"], key=lambda m: m["id"])
    if not mems:
        return None
    fig = go.Figure()
    x = list(range(1, len(mems) + 1))
    for c in VALID_CONTEXTS:
        running, ys = 0, []
        for m in mems:
            running += m["context"] == c
            ys.append(running)
        fig.add_scatter(
            x=x, y=ys, name=SCOPE_LABELS[c], mode="lines", stackgroup="one",
            line=dict(width=1.5, color=SCOPE_COLORS[c]),
            hovertemplate=f"{SCOPE_LABELS[c]}: %{{y}}<extra>after write %{{x}}</extra>",
        )
    fig.update_layout(legend_traceorder="normal")
    fig.update_xaxes(title=dict(text="Memories written, in order", font=dict(size=11, color="#8A7A90")))
    return _style(fig, 300, "Memory growth by scope")


def benchmark_bars(result: dict) -> go.Figure:
    metrics = ["Target retention", "Distractor rejection"]
    keys = ["target_retention", "distractor_rejection"]
    fig = go.Figure()
    for mode, color in [(BASELINE, "#C7BCCB"), (LEARNED, "#8E3FA8")]:
        vals = [result["metrics"][mode][k] * 100 for k in keys]
        fig.add_bar(
            name=mode, x=metrics, y=vals, marker_color=color,
            text=[f"{v:.0f}%" for v in vals], textposition="outside",
            hovertemplate="%{x}: %{y:.0f}%<extra>" + mode + "</extra>",
        )
    fig.update_layout(barmode="group", bargap=0.35, bargroupgap=0.08)
    fig.update_yaxes(range=[0, 115], ticksuffix="%")
    return _style(fig, 340, f"Held-out turns (n = {result['n_cases']})")
