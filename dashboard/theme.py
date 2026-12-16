"""Visual system and numeric formatting for the MSC dashboard."""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

INK = "#183238"
TEAL = "#087E80"
SEA = "#44A6A1"
CORAL = "#D45D45"
GOLD = "#D7A93B"
MIST = "#E7F0EE"
PAPER = "#F8FAF9"
MUTED = "#627579"
WHITE = "#FFFFFF"

COLORWAY = [TEAL, CORAL, GOLD, "#497F9B", "#82A66D", "#C17B9C", "#6E8D8E"]
STATUS_COLORS = {
    "Delivered": TEAL,
    "Docked": SEA,
    "In Transit": GOLD,
    "Delayed": CORAL,
    "Tidak Diketahui": "#9AA8A8",
}

pio.templates["msc"] = go.layout.Template(
    layout=go.Layout(
        font=dict(family="IBM Plex Sans, Segoe UI, sans-serif", size=12, color=INK),
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        colorway=COLORWAY,
        margin=dict(l=12, r=12, t=54, b=14),
        title=dict(font=dict(size=15, color=INK), x=0, xanchor="left"),
        xaxis=dict(showgrid=False, zeroline=False, linecolor="#DCE5E3"),
        yaxis=dict(showgrid=True, gridcolor="#EDF1F0", zeroline=False),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=11)),
        hoverlabel=dict(bgcolor=WHITE, bordercolor="#DCE5E3", font=dict(color=INK)),
    )
)
pio.templates.default = "msc"

STREAMLIT_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');
:root {{
  --ink: {INK}; --teal: {TEAL}; --sea: {SEA}; --coral: {CORAL};
  --gold: {GOLD}; --mist: {MIST}; --paper: {PAPER}; --muted: {MUTED};
}}
html, body, [class*="css"] {{ font-family: 'DM Sans', 'Segoe UI', sans-serif; color: var(--ink); }}
.main .block-container {{ max-width: 1440px; padding-top: 1.3rem; padding-bottom: 3rem; }}
section[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #EDF4F2 0%, #F8FAF9 72%); border-right: 1px solid #DCE5E3; }}
.dash-head {{ border-top: 4px solid var(--teal); padding: 1.1rem 0 1rem; margin-bottom: .8rem; }}
.dash-kicker {{ font: 500 .72rem 'IBM Plex Mono', monospace; letter-spacing: .12em; color: var(--teal); text-transform: uppercase; }}
.dash-head h1 {{ font-size: 1.75rem; line-height: 1.15; margin: .25rem 0 .35rem; color: var(--ink); }}
.dash-head p {{ color: var(--muted); margin: 0; font-size: .9rem; }}
.kpi-wrap {{ background: white; border: 1px solid #DCE5E3; border-top: 3px solid var(--teal); border-radius: 4px; padding: .8rem 1rem .7rem; min-height: 104px; }}
.kpi-wrap.coral {{ border-top-color: var(--coral); }}
.kpi-wrap.gold {{ border-top-color: var(--gold); }}
.kpi-label {{ font: 500 .68rem 'IBM Plex Mono', monospace; text-transform: uppercase; color: var(--muted); letter-spacing: .06em; }}
.kpi-value {{ color: var(--ink); font-size: 1.42rem; font-weight: 700; margin-top: .24rem; line-height: 1.2; }}
.kpi-note {{ color: var(--muted); font-size: .74rem; margin-top: .28rem; }}
.section-head {{ display:flex; align-items:center; gap:.6rem; margin:1.55rem 0 .55rem; font:600 .72rem 'IBM Plex Mono', monospace; color:var(--teal); text-transform:uppercase; letter-spacing:.08em; }}
.section-head:after {{ content:''; height:1px; background:#DCE5E3; flex:1; }}
.insight-row {{ border-left:3px solid var(--gold); padding:.3rem 0 .3rem .8rem; margin:.55rem 0; color:var(--ink); }}
.small-note {{ color:var(--muted); font-size:.75rem; }}
div[data-testid="stDataFrame"] {{ border:1px solid #DCE5E3; }}
</style>
"""


def format_integer(value: float | int | None) -> str:
    if value is None:
        return "-"
    return f"{int(value):,}".replace(",", ".")


def format_decimal(value: float | int | None, digits: int = 2) -> str:
    if value is None:
        return "-"
    formatted = f"{float(value):,.{digits}f}"
    return formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def format_nominal(value: float | int | None, compact: bool = True) -> str:
    if value is None:
        return "-"
    numeric = float(value)
    if compact and abs(numeric) >= 1_000_000_000:
        return f"{format_decimal(numeric / 1_000_000_000, 2)} miliar"
    if compact and abs(numeric) >= 1_000_000:
        return f"{format_decimal(numeric / 1_000_000, 1)} juta"
    return format_integer(numeric)
