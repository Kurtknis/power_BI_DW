"""
Toko Maju Sales Dashboard — Streamlit
Jalankan: streamlit run dashboard/app.py

Layout satu halaman:
  - Sidebar  : slicer (tahun, kategori, kota, saluran)
  - Baris 1  : 4 KPI card (Revenue, Transaksi, AOV, Qty) + delta MoM
  - Baris 2  : Line/area tren bulanan | Bar horizontal kategori
  - Baris 3  : Donut saluran | Bar kota | Heatmap hari x bulan
  - Baris 4  : Tabel top-10 produk
  - Expander : Insight Bisnis
  - Expander : Model Data (star schema + tabel relasi)
  - Expander : Koneksi
"""

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# Pastikan import dari folder dashboard/ berjalan dari root maupun dari dalam folder
sys.path.insert(0, str(Path(__file__).parent))

import data as D
import theme as T

# ---------------------------------------------------------------------------
# Konfigurasi halaman
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Toko Maju — Sales Dashboard",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(T.STREAMLIT_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Sidebar — slicer
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### Filter Data")
    opts = D.get_filter_options()

    sel_tahun = st.multiselect(
        "Tahun",
        options=opts["tahun"],
        default=opts["tahun"],
        help="Pilih satu atau lebih tahun",
    )
    sel_kategori = st.multiselect(
        "Kategori Produk",
        options=opts["kategori"],
        default=opts["kategori"],
    )
    sel_kota = st.multiselect(
        "Kota",
        options=opts["kota"],
        default=opts["kota"],
    )
    sel_saluran = st.multiselect(
        "Saluran",
        options=opts["saluran"],
        default=opts["saluran"],
    )

    st.divider()
    st.caption("Dashboard membaca langsung dari PostgreSQL. Cache TTL 10 menit.")
    if st.button("Hapus Cache"):
        st.cache_data.clear()
        st.rerun()

# Konversi ke None jika semua dipilih (tidak perlu filter WHERE)
f_tahun    = sel_tahun    if len(sel_tahun)    < len(opts["tahun"])    else None
f_kategori = sel_kategori if len(sel_kategori) < len(opts["kategori"]) else None
f_kota     = sel_kota     if len(sel_kota)     < len(opts["kota"])     else None
f_saluran  = sel_saluran  if len(sel_saluran)  < len(opts["saluran"])  else None

# Guard: jika semua filter dikosongkan, tampilkan pesan
if not sel_tahun or not sel_kategori or not sel_kota or not sel_saluran:
    st.warning("Pilih minimal satu nilai untuk setiap filter agar data ditampilkan.")
    st.stop()

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="dash-header">'
    '<h1>Toko Maju — Sales Dashboard</h1>'
    '<p>Penjualan retail fashion, Tangerang Selatan &nbsp;|&nbsp; '
    'Data: 2023-01-01 s.d. 2024-12-31</p>'
    '</div>',
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Ambil data
# ---------------------------------------------------------------------------
df_kpi     = D.get_kpi_total(f_tahun, f_kategori, f_kota, f_saluran)
df_bulanan = D.get_kpi_per_bulan(f_tahun, f_kategori, f_kota, f_saluran)
df_kat     = D.get_revenue_kategori(f_tahun, f_kota, f_saluran)
df_produk  = D.get_top_produk(10, f_tahun, f_kategori, f_kota, f_saluran)
df_saluran = D.get_revenue_saluran(f_tahun, f_kategori, f_kota)
df_heatmap = D.get_heatmap_hari_bulan(f_tahun, f_kategori, f_saluran)
df_kota    = D.get_revenue_kota(f_tahun, f_kategori, f_saluran)

# State kosong — tampilkan rapi
def _empty(df: pd.DataFrame, label: str) -> bool:
    if df.empty or df.iloc[0].isna().all():
        st.info(f"Tidak ada data untuk filter aktif: {label}.")
        return True
    return False


# ---------------------------------------------------------------------------
# Baris 1 — KPI Cards
# ---------------------------------------------------------------------------
st.markdown('<div class="section-label">Ringkasan</div>', unsafe_allow_html=True)

kpi = df_kpi.iloc[0]
rev_total  = int(kpi["total_revenue"])  if pd.notna(kpi["total_revenue"])  else 0
trx_total  = int(kpi["total_transaksi"]) if pd.notna(kpi["total_transaksi"]) else 0
aov_total  = int(kpi["aov"])             if pd.notna(kpi["aov"])             else 0
qty_total  = int(kpi["total_qty"])       if pd.notna(kpi["total_qty"])       else 0

# Delta MoM: ambil baris terakhir dari view bulanan
mom_rev = mom_trx = None
if not df_bulanan.empty:
    last = df_bulanan.iloc[-1]
    mom_rev = float(last["mom_pct"]) if pd.notna(last["mom_pct"]) else None
    # MoM transaksi: bandingkan baris terakhir dan sebelumnya
    if len(df_bulanan) >= 2:
        prev = df_bulanan.iloc[-2]
        if pd.notna(prev["transaksi"]) and prev["transaksi"] > 0:
            mom_trx = round(
                (last["transaksi"] - prev["transaksi"])
                * 100.0 / prev["transaksi"], 1
            )

c1, c2, c3, c4 = st.columns(4)

def _kpi_html(label: str, value: str, delta_txt: str, delta_cls: str) -> str:
    return (
        f'<div class="kpi-card">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="{delta_cls}">{delta_txt}</div>'
        f'</div>'
    )

d_rev, d_rev_cls   = T.fmt_delta(mom_rev)
d_trx, d_trx_cls   = T.fmt_delta(mom_trx)
d_aov, d_aov_cls   = T.fmt_delta(None)   # AOV delta tidak dihitung per bulan terakhir
d_qty, d_qty_cls   = "Total unit terjual", "kpi-delta-neu"

with c1:
    st.markdown(_kpi_html("Total Revenue", T.fmt_rupiah(rev_total, singkat=True), d_rev, d_rev_cls), unsafe_allow_html=True)
with c2:
    st.markdown(_kpi_html("Total Transaksi", f"{trx_total:,}".replace(",", "."), d_trx, d_trx_cls), unsafe_allow_html=True)
with c3:
    st.markdown(_kpi_html("Average Order Value", T.fmt_rupiah(aov_total), d_aov, d_aov_cls), unsafe_allow_html=True)
with c4:
    st.markdown(_kpi_html("Total Qty Terjual", f"{qty_total:,}".replace(",", "."), d_qty, d_qty_cls), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Baris 2 — Tren bulanan (line/area) | Revenue per kategori (bar horizontal)
# ---------------------------------------------------------------------------
st.markdown('<div class="section-label">Tren & Komposisi</div>', unsafe_allow_html=True)
col_tren, col_kat = st.columns([3, 2])

with col_tren:
    if not _empty(df_bulanan, "tren bulanan"):
        df_b = df_bulanan.copy()
        df_b["periode"] = df_b["tahun"].astype(str) + "-" + df_b["bulan"].astype(str).str.zfill(2)
        df_b["revenue_jt"] = df_b["revenue"] / 1_000_000

        fig = go.Figure()
        for yr in sorted(df_b["tahun"].unique()):
            sub = df_b[df_b["tahun"] == yr]
            warna = T.BIRU_TUA if yr == sorted(df_b["tahun"].unique())[0] else T.ORANYE
            fill_clr = "rgba(31,78,121,0.08)" if yr == sorted(df_b["tahun"].unique())[0] else "rgba(244,119,46,0.08)"
            fig.add_trace(go.Scatter(
                x=sub["bulan"], y=sub["revenue_jt"],
                mode="lines+markers",
                name=str(yr),
                line=dict(color=warna, width=2.5),
                marker=dict(size=5),
                fill="tozeroy",
                fillcolor=fill_clr,
                hovertemplate="Bulan %{x}<br>Revenue: Rp %{customdata:,.0f}<extra>" + str(yr) + "</extra>",
                customdata=sub["revenue"],
            ))

        fig.update_layout(
            title="Revenue Bulanan Tumbuh di Kuartal Q3 Tiap Tahun",
            xaxis=dict(title="Bulan", tickvals=list(range(1, 13)),
                       ticktext=["Jan","Feb","Mar","Apr","Mei","Jun",
                                 "Jul","Agu","Sep","Okt","Nov","Des"]),
            yaxis=dict(title="Revenue (Juta Rp)"),
            legend=dict(title="Tahun"),
            height=300,
        )
        st.plotly_chart(fig, use_container_width=True)

with col_kat:
    if not _empty(df_kat, "kategori"):
        df_k = df_kat.copy()
        df_k["revenue_jt"] = df_k["revenue"] / 1_000_000
        df_k = df_k.sort_values("revenue_jt")

        fig = px.bar(
            df_k, x="revenue_jt", y="kategori",
            orientation="h",
            color="kategori",
            color_discrete_sequence=T.KATEGORI_COLORS,
            text=df_k["revenue_jt"].apply(lambda v: f"Rp {v:,.1f} Jt".replace(",", ".")),
            labels={"revenue_jt": "Revenue (Juta Rp)", "kategori": ""},
            title="Alas Kaki Mendominasi Revenue di Semua Filter",
        )
        fig.update_traces(textposition="outside", showlegend=False)
        fig.update_layout(height=300, showlegend=False,
                          yaxis=dict(automargin=True))
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Baris 3 — Donut saluran | Bar kota | Heatmap hari x bulan
# ---------------------------------------------------------------------------
st.markdown('<div class="section-label">Distribusi</div>', unsafe_allow_html=True)
col_donut, col_kota, col_heat = st.columns([1, 1, 2])

with col_donut:
    if not _empty(df_saluran, "saluran"):
        warna_sal = [T.SALURAN_COLORS.get(s, T.BIRU_MID) for s in df_saluran["saluran"]]
        fig = go.Figure(go.Pie(
            labels=df_saluran["saluran"],
            values=df_saluran["revenue"],
            hole=0.52,
            marker_colors=warna_sal,
            textinfo="label+percent",
            textfont_size=11,
            hovertemplate="%{label}<br>Revenue: Rp %{value:,}<br>%{percent}<extra></extra>",
        ))
        fig.update_layout(
            title="Ketiga Saluran Berkontribusi Setara (~33%)",
            height=280,
            showlegend=False,
            margin=dict(l=8, r=8, t=48, b=8),
        )
        st.plotly_chart(fig, use_container_width=True)

with col_kota:
    if not _empty(df_kota, "kota"):
        df_ko = df_kota.copy()
        df_ko["revenue_jt"] = df_ko["revenue"] / 1_000_000
        df_ko = df_ko.sort_values("revenue_jt")
        fig = px.bar(
            df_ko, x="revenue_jt", y="kota",
            orientation="h",
            color_discrete_sequence=[T.BIRU_MID],
            text=df_ko["revenue_jt"].apply(lambda v: f"{v:,.0f}".replace(",", ".")),
            labels={"revenue_jt": "Revenue (Juta Rp)", "kota": ""},
            title="Tangerang Selatan Jauh di Atas Kota Lain",
        )
        fig.update_traces(textposition="outside", marker_color=T.BIRU_MID)
        fig.update_layout(height=280, yaxis=dict(automargin=True))
        st.plotly_chart(fig, use_container_width=True)

with col_heat:
    if not _empty(df_heatmap, "heatmap"):
        URUTAN_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
        NAMA_BULAN_PENDEK = {
            1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr",
            5: "Mei", 6: "Jun", 7: "Jul", 8: "Agu",
            9: "Sep", 10: "Okt", 11: "Nov", 12: "Des",
        }
        pivot = (
            df_heatmap
            .groupby(["nama_hari", "bulan"], as_index=False)["transaksi"]
            .sum()
            .pivot(index="nama_hari", columns="bulan", values="transaksi")
            .reindex(URUTAN_HARI)
        )
        pivot.columns = [NAMA_BULAN_PENDEK.get(c, c) for c in pivot.columns]

        fig = px.imshow(
            pivot,
            color_continuous_scale=[[0, T.BIRU_MUDA], [1, T.BIRU_TUA]],
            aspect="auto",
            labels=dict(x="Bulan", y="Hari", color="Transaksi"),
            title="Rabu–Jumat Paling Aktif; Puncak di September",
        )
        fig.update_coloraxes(showscale=False)
        fig.update_layout(height=280, margin=dict(l=8, r=8, t=48, b=8))
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Baris 4 — Tabel top-10 produk
# ---------------------------------------------------------------------------
st.markdown('<div class="section-label">Detail Produk</div>', unsafe_allow_html=True)

if not _empty(df_produk, "produk"):
    df_tbl = df_produk.copy()
    df_tbl["revenue_fmt"]   = df_tbl["revenue"].apply(T.fmt_rupiah)
    df_tbl["avg_harga_fmt"] = df_tbl["avg_harga"].apply(T.fmt_rupiah) if "avg_harga" in df_tbl.columns else "-"
    df_tbl["qty_fmt"]       = df_tbl["qty"].apply(lambda v: f"{int(v):,}".replace(",", "."))
    df_tbl["trx_fmt"]       = df_tbl["transaksi"].apply(lambda v: f"{int(v):,}".replace(",", "."))

    st.markdown("**Top-10 Produk berdasarkan Revenue (konteks filter aktif)**")
    st.dataframe(
        df_tbl[["nama_produk", "kategori", "revenue_fmt", "trx_fmt", "qty_fmt"]].rename(columns={
            "nama_produk":   "Produk",
            "kategori":      "Kategori",
            "revenue_fmt":   "Revenue",
            "trx_fmt":       "Transaksi",
            "qty_fmt":       "Qty",
        }),
        use_container_width=True,
        hide_index=True,
        height=320,
    )

# ---------------------------------------------------------------------------
# Expander — Insight Bisnis
# ---------------------------------------------------------------------------
with st.expander("Insight Bisnis", expanded=True):
    df_ins = D.get_insight_data()
    if not df_ins.empty:
        ins = df_ins.iloc[0]

        rev_2023     = int(ins["rev_2023"])     if pd.notna(ins["rev_2023"])     else 0
        rev_2024     = int(ins["rev_2024"])     if pd.notna(ins["rev_2024"])     else 0
        yoy          = float(ins["yoy_pct"])    if pd.notna(ins["yoy_pct"])      else 0
        top_kat      = ins["top_kategori"]
        top_kat_rev  = int(ins["top_kategori_rev"])
        top_prod     = ins["top_produk"]
        top_prod_rev = int(ins["top_produk_rev"])
        kota_dom     = ins["kota_dominan"]
        kota_pct     = float(ins["kota_dominan_pct"]) if pd.notna(ins["kota_dominan_pct"]) else 0
        bln_terbaik  = f"{ins['bulan_terbaik_nama']} {int(ins['bulan_terbaik_tahun'])}"
        bln_rev      = int(ins["bulan_terbaik_rev"])
        top_sal      = ins["top_saluran"]
        top_sal_pct  = float(ins["top_saluran_pct"]) if pd.notna(ins["top_saluran_pct"]) else 0

        arah_yoy = "turun" if yoy < 0 else "naik"
        tanda_yoy = "" if yoy < 0 else "+"

        i1, i2, i3 = st.columns(3)

        with i1:
            st.markdown(f"""
**Kategori Alas Kaki Mendominasi Portfolio**

Kategori **{top_kat}** menghasilkan {T.fmt_rupiah(top_kat_rev, singkat=True)} dari
total revenue, menjadikannya kategori terkuat.
Produk terlarisnya adalah **{top_prod}** ({T.fmt_rupiah(top_prod_rev, singkat=True)}).

*Rekomendasi:* Prioritaskan stok dan promosi kategori {top_kat},
terutama {top_prod}, untuk mempertahankan kontribusi revenue.
""")

        with i2:
            st.markdown(f"""
**{kota_dom} Menyumbang {kota_pct:.0f}% Revenue**

Pelanggan dari **{kota_dom}** mendominasi dengan porsi {kota_pct:.1f}%
dari total revenue seluruh kota. Kota lain di Jabodetabek masing-masing
berkontribusi di bawah 20%.

*Rekomendasi:* Ekspansi program loyalitas ke kota-kota dengan gap terbesar
(Bekasi, Depok, Bogor) untuk diversifikasi basis pelanggan.
""")

        with i3:
            st.markdown(f"""
**Revenue 2024 {arah_yoy.title()} {abs(yoy):.1f}% vs 2023**

Revenue 2023: {T.fmt_rupiah(rev_2023, singkat=True)} —
Revenue 2024: {T.fmt_rupiah(rev_2024, singkat=True)}
(YoY: {tanda_yoy}{yoy:.1f}%).
Puncak penjualan terjadi pada **{bln_terbaik}**
({T.fmt_rupiah(bln_rev, singkat=True)}).

*Rekomendasi:* Perkuat kampanye promosi menjelang {ins['bulan_terbaik_nama']}
dan tinjau penyebab penurunan bulan-bulan lemah (Jun–Jul 2024).
""")

# ---------------------------------------------------------------------------
# Expander — Model Data
# ---------------------------------------------------------------------------
with st.expander("Model Data — Star Schema"):
    st.markdown("""
Diagram di bawah menunjukkan relasi antar tabel warehouse.
Semua relasi `1 : *`, filter mengalir satu arah dari dimensi ke fakta.
""")

    mmd_path = Path(__file__).parent.parent / "docs" / "star_schema.mmd"
    if mmd_path.exists():
        mmd_text = mmd_path.read_text()
        # Render sebagai code block; Streamlit belum support Mermaid native
        st.code(mmd_text, language="text")
        st.caption(
            "Diagram di atas adalah kode Mermaid. "
            "Paste ke https://mermaid.live untuk render visual."
        )

    st.markdown("**Tabel Relasi**")
    st.dataframe(
        pd.DataFrame([
            {"Tabel Fakta": "fact_penjualan", "FK":        "tanggal_key",   "Tabel Dimensi": "dim_tanggal",   "PK": "tanggal_key",   "Kardinalitas": "1 : *"},
            {"Tabel Fakta": "fact_penjualan", "FK":        "produk_key",    "Tabel Dimensi": "dim_produk",    "PK": "produk_key",    "Kardinalitas": "1 : *"},
            {"Tabel Fakta": "fact_penjualan", "FK":        "pelanggan_key", "Tabel Dimensi": "dim_pelanggan", "PK": "pelanggan_key", "Kardinalitas": "1 : *"},
            {"Tabel Fakta": "fact_penjualan", "FK":        "saluran_key",   "Tabel Dimensi": "dim_saluran",   "PK": "saluran_key",   "Kardinalitas": "1 : *"},
        ]),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("**Ukuran Tabel**")
    st.dataframe(
        pd.DataFrame([
            {"Tabel": "fact_penjualan", "Baris": "4.260",  "Keterangan": "Grain: 1 item produk per transaksi"},
            {"Tabel": "dim_tanggal",    "Baris": "731",    "Keterangan": "2023-01-01 s.d. 2024-12-31"},
            {"Tabel": "dim_produk",     "Baris": "22",     "Keterangan": "22 produk unik"},
            {"Tabel": "dim_pelanggan",  "Baris": "4.125",  "Keterangan": "Nama + kota unik"},
            {"Tabel": "dim_saluran",    "Baris": "15",     "Keterangan": "3 saluran × 5 metode bayar"},
        ]),
        use_container_width=True,
        hide_index=True,
    )

# ---------------------------------------------------------------------------
# Expander — Koneksi
# ---------------------------------------------------------------------------
with st.expander("Koneksi Database"):
    st.markdown("Detail koneksi PostgreSQL yang digunakan dashboard ini:")
    for k, v in D.CONN_INFO.items():
        st.markdown(f"- **{k}**: `{v}`")
    st.caption("Password tidak ditampilkan. Konfigurasi lengkap ada di file `.env`.")
