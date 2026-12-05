"""Plotly presentation helpers; probability calculations live in engine.py."""
import plotly.graph_objects as go

from clutchlab.engine import Outcome, Sensitivity, Simulation

LIME = "#b9f65d"
BLUE = "#77b6ff"
MUTED = "#9caec4"


def style(fig: go.Figure, *, height: int = 350) -> go.Figure:
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", size=14, color="#ecf1f8"),
        margin=dict(l=25, r=20, t=30, b=45), height=height,
        legend=dict(orientation="h", y=1.15, x=0),
        hoverlabel=dict(font_size=14),
    )
    fig.update_xaxes(gridcolor="#263244", zerolinecolor="#64748b")
    fig.update_yaxes(gridcolor="#263244", zerolinecolor="#64748b")
    return fig


def distribution_chart(exact: Outcome, mc: Simulation, color: str) -> go.Figure:
    margins = sorted(set(exact.distribution) | set(mc.outcome.distribution))
    fig = go.Figure()
    fig.add_bar(x=margins, y=[100 * exact.distribution.get(x, 0) for x in margins],
                name="Exact DP", marker_color=color, opacity=0.75,
                hovertemplate="Margin: %{x:+d} points<br>Exact probability: %{y:.3f}%<extra></extra>")
    fig.add_scatter(x=margins, y=[100 * mc.outcome.distribution.get(x, 0) for x in margins],
                    name="Monte Carlo", mode="markers", marker=dict(color="#ffffff", size=6, symbol="circle-open"),
                    hovertemplate="Margin: %{x:+d} points<br>Simulated probability: %{y:.3f}%<extra></extra>")
    fig.add_vline(x=0, line_dash="dot", line_color=MUTED)
    fig.update_layout(xaxis_title="Final home − away margin (points)", yaxis_title="Probability (%)",
                      bargap=0.15, yaxis_rangemode="tozero")
    fig.update_xaxes(dtick=1 if len(margins) < 40 else None)
    return style(fig)


def sensitivity_chart(result: Sensitivity, current_p: float, two: Outcome, three: Outcome) -> go.Figure:
    fig = go.Figure()
    for name, values, color in (("Take a 2", result.take_two, BLUE), ("Take a 3", result.take_three, LIME)):
        fig.add_scatter(x=result.probabilities * 100, y=values * 100, name=name, mode="lines",
                        line=dict(color=color, width=3),
                        hovertemplate="Forced next 3P accuracy: %{x:.1f}%<br>Win probability: %{y:.3f}%<extra>%{fullData.name}</extra>")
    fig.add_vline(x=current_p * 100, line_dash="dot", line_color=MUTED,
                  annotation_text="Current", annotation_position="top right")
    for outcome, color in ((two, BLUE), (three, LIME)):
        fig.add_scatter(x=[current_p * 100], y=[outcome.win * 100], mode="markers",
                        marker=dict(size=10, color=color), showlegend=False,
                        hovertemplate="Current accuracy: %{x:.2f}%<br>Win probability: %{y:.3f}%<extra></extra>")
    if result.crossing is not None:
        fig.add_vline(x=result.crossing * 100, line_color="#f0bd65", line_dash="dash",
                      annotation_text=f"Break-even {result.crossing:.1%}", annotation_position="bottom right")
    fig.update_layout(xaxis_title="Next forced three: make probability (%)",
                      yaxis_title="Exact regulation-win probability (%)",
                      xaxis_range=[0, 100], yaxis_rangemode="tozero", hovermode="x unified")
    return style(fig, height=380)


def posterior_chart(summary, home, away):
    labels=[f"{r['Team']} · {r['Shot']}P (n={r['Attempts']})" for r in summary]
    means=[r["Posterior mean (%)"] for r in summary]
    fig=go.Figure()
    fig.add_scatter(x=means,y=labels,mode="markers",name="Posterior mean + 90% interval",
                    marker=dict(size=10,color=LIME),
                    error_x=dict(type="data",symmetric=False,
                                 array=[r["90% posterior high (%)"]-m for r,m in zip(summary,means)],
                                 arrayminus=[m-r["90% posterior low (%)"] for r,m in zip(summary,means)]),
                    hovertemplate="%{y}<br>Posterior mean: %{x:.2f}%<extra></extra>")
    current=[getattr(home if r["Team"]=="home" else away,"two_pct" if r["Shot"]==2 else "three_pct")*100 for r in summary]
    fig.add_scatter(x=current,y=labels,mode="markers",name="Current model setting",
                    marker=dict(size=9,color=BLUE,symbol="diamond"),
                    hovertemplate="%{y}<br>Current setting: %{x:.2f}%<extra></extra>")
    fig.update_layout(xaxis_title="Shot make probability (%)",yaxis_title="Team / shot category (attempts)",xaxis_range=[0,100])
    return style(fig,height=340)
