"""
Palet warna dan template Plotly untuk dashboard Toko Maju.

Palet terbatas: satu warna utama (biru tua), satu aksen (oranye), plus netral.
Tidak ada gradient berlebihan, tidak ada ikon dekoratif.
"""

# ---------------------------------------------------------------------------
# Warna dasar
# ---------------------------------------------------------------------------
BIRU_TUA   = "#1F4E79"   # warna utama — bar, line, header
BIRU_MID   = "#2E75B6"   # varian lebih terang
BIRU_MUDA  = "#BDD7EE"   # fill area chart, bar sekunder
ORANYE     = "#F4772E"   # aksen — highlight, delta positif
MERAH      = "#C00000"   # delta negatif
HIJAU      = "#375623"   # delta positif alternatif (teks)
ABU_GELAP  = "#404040"   # teks utama
ABU_MUDA   = "#F2F2F2"   # background card
PUTIH      = "#FFFFFF"

# Palet kategori (8 kategori produk)
KATEGORI_COLORS = [
    "#1F4E79",  # Aksesori
    "#2E75B6",  # Alas Kaki
    "#4BACC6",  # Atasan Pria
    "#70AD47",  # Atasan Wanita
    "#F4772E",  # Bawahan Pria
    "#ED7D31",  # Bawahan Wanita
    "#A9D18E",  # Outerwear
    "#BDD7EE",  # Tas
]

# Palet saluran (3 saluran)
SALURAN_COLORS = {
    "Online":      BIRU_TUA,
    "Offline":     ORANYE,
    "Marketplace": BIRU_MID,
}

# ---------------------------------------------------------------------------
# Template Plotly
# ---------------------------------------------------------------------------
import plotly.graph_objects as go
import plotly.io as pio

PLOTLY_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color=ABU_GELAP),
        paper_bgcolor=PUTIH,
        plot_bgcolor=PUTIH,
        margin=dict(l=16, r=16, t=40, b=16),
        colorway=KATEGORI_COLORS,
        title=dict(
            font=dict(size=13, color=BIRU_TUA),
            x=0.0,
            xanchor="left",
            pad=dict(l=0, t=0),
        ),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            linecolor="#D9D9D9",
            tickfont=dict(size=11),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#F2F2F2",
            zeroline=False,
            tickfont=dict(size=11),
        ),
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="rgba(0,0,0,0)",
            font=dict(size=11),
        ),
        hoverlabel=dict(
            bgcolor=PUTIH,
            bordercolor="#D9D9D9",
            font=dict(size=11, color=ABU_GELAP),
        ),
    )
)

pio.templates["toko_maju"] = PLOTLY_TEMPLATE
pio.templates.default = "toko_maju"


# ---------------------------------------------------------------------------
# CSS untuk Streamlit
# ---------------------------------------------------------------------------
STREAMLIT_CSS = f"""
<style>
  /* Layout utama */
  .main .block-container {{
      padding-top: 1rem;
      padding-bottom: 2rem;
      max-width: 1280px;
  }}

  /* Header halaman */
  .dash-header {{
      background: {BIRU_TUA};
      color: {PUTIH};
      padding: 0.75rem 1.25rem;
      border-radius: 6px;
      margin-bottom: 1rem;
  }}
  .dash-header h1 {{
      margin: 0;
      font-size: 1.25rem;
      font-weight: 600;
      letter-spacing: 0.01em;
  }}
  .dash-header p {{
      margin: 0;
      font-size: 0.8rem;
      opacity: 0.75;
  }}

  /* KPI card */
  .kpi-card {{
      background: {ABU_MUDA};
      border-left: 4px solid {BIRU_TUA};
      border-radius: 4px;
      padding: 0.75rem 1rem;
  }}
  .kpi-label {{
      font-size: 0.75rem;
      color: {ABU_GELAP};
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 0.2rem;
  }}
  .kpi-value {{
      font-size: 1.5rem;
      font-weight: 700;
      color: {BIRU_TUA};
      line-height: 1.2;
  }}
  .kpi-delta-pos {{
      font-size: 0.75rem;
      color: {HIJAU};
      font-weight: 600;
  }}
  .kpi-delta-neg {{
      font-size: 0.75rem;
      color: {MERAH};
      font-weight: 600;
  }}
  .kpi-delta-neu {{
      font-size: 0.75rem;
      color: {ABU_GELAP};
  }}

  /* Divider section */
  .section-label {{
      font-size: 0.7rem;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #888;
      border-bottom: 1px solid #E0E0E0;
      padding-bottom: 0.25rem;
      margin: 0.5rem 0 0.75rem 0;
  }}

  /* Tabel detail */
  .dataframe tbody tr:hover td {{
      background-color: {BIRU_MUDA} !important;
  }}

  /* Sidebar */
  section[data-testid="stSidebar"] {{
      background: #F8FAFB;
  }}
</style>
"""


# ---------------------------------------------------------------------------
# Helper format angka rupiah
# ---------------------------------------------------------------------------
def fmt_rupiah(nilai: float, singkat: bool = False) -> str:
    """Format angka ke string Rupiah dengan pemisah titik."""
    if nilai is None:
        return "Rp -"
    if singkat:
        if nilai >= 1_000_000_000:
            return f"Rp {nilai/1_000_000_000:,.2f} M".replace(",", "X").replace(".", ".").replace("X", ".")
        if nilai >= 1_000_000:
            return f"Rp {nilai/1_000_000:,.1f} Jt".replace(",", "X").replace(".", ",").replace("X", ".")
    # Format penuh dengan pemisah titik gaya Indonesia
    bagian = f"{int(nilai):,}".replace(",", ".")
    return f"Rp {bagian}"


def fmt_delta(pct: float | None) -> tuple[str, str]:
    """Kembalikan (teks_delta, css_class) untuk badge delta."""
    if pct is None:
        return "-", "kpi-delta-neu"
    tanda = "+" if pct >= 0 else ""
    css = "kpi-delta-pos" if pct >= 0 else "kpi-delta-neg"
    return f"{tanda}{pct:.1f}% vs bulan lalu", css
