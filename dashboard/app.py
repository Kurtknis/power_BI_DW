"""One-page Streamlit dashboard for MSC shipment operations."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))

import data as D
import theme as T

st.set_page_config(
    page_title="MSC | Shipment Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(T.STREAMLIT_CSS, unsafe_allow_html=True)

MONTH_NAMES = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember",
}

with st.sidebar:
    st.markdown("### Filter Pengiriman")
    options = D.get_filter_options()
    months = st.multiselect(
        "Bulan",
        options=options["months"],
        default=options["months"],
        format_func=lambda value: MONTH_NAMES.get(value, str(value)),
    )
    countries = st.multiselect("Negara tujuan", options=options["countries"], default=options["countries"])
    categories = st.multiselect("Kategori", options=options["categories"], default=options["categories"])
    statuses = st.multiselect("Status", options=options["statuses"], default=options["statuses"])
    vessels = st.multiselect("Kapal", options=options["vessels"], default=options["vessels"])
    st.divider()
    st.caption(f"PostgreSQL · {D.CONN_INFO['host']}:{D.CONN_INFO['port']}")
    if st.button("Bersihkan cache"):
        st.cache_data.clear()
        st.rerun()

filters = {
    "months": months,
    "countries": countries,
    "categories": categories,
    "statuses": statuses,
    "vessels": vessels,
}

st.markdown(
    """
    <header class="dash-head">
      <div class="dash-kicker">MSC · Indonesia / Global Routes · H1 2026</div>
      <h1>Shipment Intelligence</h1>
      <p>Volume, nilai nominal sumber, dan ketepatan kedatangan per pengiriman.</p>
    </header>
    """,
    unsafe_allow_html=True,
)
st.caption("Nilai nominal memakai unit harga pada sumber; mata uang tidak dinyatakan.")

kpi_frame = D.get_kpis(filters)
kpi = kpi_frame.iloc[0] if not kpi_frame.empty else {}
metric_values = [
    ("Total nilai*", T.format_nominal(kpi.get("total_nilai")), "nominal sumber · mata uang tidak diketahui", ""),
    ("Volume", f"{T.format_decimal(kpi.get('total_qty_ton'), 2)} ton", "sudah disetarakan ke ton", "gold"),
    ("Shipment", T.format_integer(kpi.get("shipment_count")), "shipment_id unik", ""),
    ("On-time", f"{T.format_decimal(kpi.get('ontime_rate_pct'), 1)}%" if pd.notna(kpi.get("ontime_rate_pct")) else "-", f"rata-rata delay {T.format_decimal(kpi.get('avg_delay_days'), 1)} hari", "coral"),
]
cols = st.columns(4)
for column, (label, value, note, variant) in zip(cols, metric_values, strict=True):
    with column:
        st.markdown(
            f'<div class="kpi-wrap {variant}"><div class="kpi-label">{label}</div>'
            f'<div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>',
            unsafe_allow_html=True,
        )


def section(title: str) -> None:
    st.markdown(f'<div class="section-head">{title}</div>', unsafe_allow_html=True)


def show_empty(frame: pd.DataFrame, label: str) -> bool:
    if frame.empty:
        st.info(f"Tidak ada hasil untuk filter {label}.")
        return True
    return False


monthly = D.get_monthly(filters)
destinations = D.get_destinations(filters)
categories_data = D.get_categories(filters)
products = D.get_products(filters)
statuses_data = D.get_statuses(filters)
vessels_data = D.get_vessels(filters)
route_data = D.get_route_heatmap(filters)

section("Arus Semester")
left, right = st.columns([1.45, 1])
with left:
    if not show_empty(monthly, "bulan"):
        monthly = monthly.copy()
        monthly["periode"] = monthly["nama_bulan"] + " " + monthly["tahun"].astype(str)
        fig = px.line(
            monthly,
            x="periode",
            y="total_nilai",
            markers=True,
            custom_data=["shipment_count", "qty_ton"],
            title="Nilai nominal bergerak sepanjang enam bulan",
            labels={"periode": "Periode", "total_nilai": "Nilai nominal sumber"},
        )
        fig.update_traces(
            line=dict(color=T.TEAL, width=3),
            marker=dict(size=8, color=T.CORAL),
            hovertemplate="%{x}<br>Nominal: %{y:,.0f}<br>Shipment: %{customdata[0]}<br>Volume: %{customdata[1]:,.2f} ton<extra></extra>",
        )
        fig.update_layout(height=340, xaxis_tickangle=-20)
        st.plotly_chart(fig, width="stretch")
with right:
    if not show_empty(destinations, "negara tujuan"):
        fig = px.bar(
            destinations.sort_values("qty_ton"),
            x="qty_ton", y="destination_country", orientation="h",
            color="total_nilai", color_continuous_scale=[T.MIST, T.TEAL],
            title="China memimpin volume pengiriman",
            labels={"qty_ton": "Volume (ton)", "destination_country": "", "total_nilai": "Nilai nominal"},
        )
        fig.update_layout(height=340, coloraxis_showscale=False, yaxis=dict(automargin=True))
        st.plotly_chart(fig, width="stretch")

section("Komposisi Muatan dan Status")
col_product, col_status = st.columns([1.35, 1])
with col_product:
    if not show_empty(products, "produk"):
        fig = px.treemap(
            products,
            path=[px.Constant("Kategori"), "category", "product_name"],
            values="qty_ton",
            color="category",
            color_discrete_sequence=T.COLORWAY,
            custom_data=["total_nilai", "shipment_count"],
            title="Muatan terkonsentrasi pada beberapa kategori produk",
        )
        fig.update_traces(
            hovertemplate="%{label}<br>Volume: %{value:,.2f} ton<br>Nilai nominal: %{customdata[0]:,.0f}<br>Shipment: %{customdata[1]}<extra></extra>"
        )
        fig.update_layout(height=360, margin=dict(l=8, r=8, t=54, b=8))
        st.plotly_chart(fig, width="stretch")
with col_status:
    if not show_empty(statuses_data, "status"):
        fig = px.pie(
            statuses_data,
            names="status", values="shipment_count", hole=0.58,
            color="status", color_discrete_map=T.STATUS_COLORS,
            title="Status shipment saat ini",
        )
        fig.update_traces(textposition="inside", textinfo="label+percent")
        fig.update_layout(height=360, margin=dict(l=8, r=8, t=54, b=8), showlegend=False)
        st.plotly_chart(fig, width="stretch")

section("Ketepatan Rute")
col_vessel, col_route = st.columns([1, 1.4])
with col_vessel:
    vessel_chart = vessels_data.dropna(subset=["avg_delay_days"]) if not vessels_data.empty else vessels_data
    if not show_empty(vessel_chart, "kapal"):
        fig = px.bar(
            vessel_chart.sort_values("avg_delay_days"),
            x="avg_delay_days", y="vessel_name", orientation="h",
            color="avg_delay_days", color_continuous_scale=[T.SEA, T.GOLD, T.CORAL],
            title="Rata-rata delay berbeda antar kapal",
            labels={"avg_delay_days": "Delay rata-rata (hari)", "vessel_name": ""},
            hover_data={"shipment_count": True, "ontime_rate_pct": ":.1f"},
        )
        fig.add_vline(x=0, line_color=T.MUTED, line_dash="dot")
        fig.update_layout(height=390, coloraxis_showscale=False, yaxis=dict(automargin=True))
        st.plotly_chart(fig, width="stretch")
with col_route:
    route_chart = route_data.pivot(index="origin_city", columns="destination_country", values="avg_delay_days") if not route_data.empty else route_data
    if not show_empty(route_data, "rute"):
        fig = px.imshow(
            route_chart,
            color_continuous_scale=[T.TEAL, "#F3F5F2", T.CORAL],
            color_continuous_midpoint=0,
            aspect="auto",
            labels={"x": "Negara tujuan", "y": "Kota asal", "color": "Delay (hari)"},
            title="Delay rute: hijau lebih awal, merah lebih lambat",
        )
        fig.update_layout(height=390, margin=dict(l=8, r=8, t=54, b=8))
        st.plotly_chart(fig, width="stretch")

section("Insight Terfilter")
insights = D.get_insights(filters)
destination_insight = insights["destination"]
category_insight = insights["category"]
route_insight = insights["route"]
insight_cols = st.columns(3)
if not destination_insight.empty:
    item = destination_insight.iloc[0]
    insight_cols[0].markdown(
        f'<div class="insight-row"><b>{item["destination_country"]}</b> menyerap volume terbesar: '
        f'{T.format_decimal(item["qty_ton"], 2)} ton ({T.format_decimal(item["volume_share_pct"], 1)}%).</div>',
        unsafe_allow_html=True,
    )
if not category_insight.empty:
    item = category_insight.iloc[0]
    insight_cols[1].markdown(
        f'<div class="insight-row">Kategori <b>{item["category"]}</b> memimpin dengan '
        f'{T.format_decimal(item["qty_ton"], 2)} ton ({T.format_decimal(item["volume_share_pct"], 1)}%).</div>',
        unsafe_allow_html=True,
    )
if not route_insight.empty:
    item = route_insight.iloc[0]
    insight_cols[2].markdown(
        f'<div class="insight-row">Rute <b>{item["origin_city"]}–{item["destination_country"]}</b> '
        f'mencatat delay rata-rata {T.format_decimal(item["avg_delay_days"], 1)} hari '
        f'({T.format_integer(item["shipment_count"])} shipment terukur).</div>',
        unsafe_allow_html=True,
    )

section("Rincian Shipment")
detail = D.get_detail(filters)
if not detail.empty:
    detail = detail.rename(columns={
        "shipment_id": "Shipment ID", "shipment_date": "Tanggal", "customer_name": "Pelanggan",
        "product_name": "Produk", "category": "Kategori", "qty_ton": "Volume (ton)",
        "unit_price": "Harga/unit sumber", "total_nilai": "Nilai nominal sumber",
        "vessel_name": "Kapal", "origin_port": "Pelabuhan asal", "destination_port": "Pelabuhan tujuan",
        "destination_country": "Negara tujuan", "status": "Status", "delay_hari": "Delay (hari)",
    })
    st.dataframe(detail, width="stretch", hide_index=True, height=330)

with st.expander("Model Data"):
    diagram = ROOT / "docs" / "star_schema.mmd"
    if diagram.exists():
        st.code(diagram.read_text(encoding="utf-8"), language="mermaid")
    st.dataframe(D.get_model_counts(), width="stretch", hide_index=True)
    st.caption("Grain fakta: satu baris per shipment_id. shipment_date, ETD, ETA, dan docking memakai role-playing dim_date.")

with st.expander("Koneksi dan Asumsi"):
    st.write(f"PostgreSQL: {D.CONN_INFO['host']}:{D.CONN_INFO['port']} · database {D.CONN_INFO['database']} · user {D.CONN_INFO['user']}")
    st.write("Credential dibaca dari .env dan tidak ditampilkan. Mata uang unit_price tidak tersedia di CSV; nilai agregat hanya nominal sumber.")
    st.write("Shipment tanpa docking date tidak disertakan dalam denominator on-time rate.")
