"""
Koneksi database dan fungsi query untuk dashboard Toko Maju.

Semua agregasi dilakukan di SQL (JOIN fact + dim via VIEW).
Pandas hanya menerima hasil dan melakukan formatting/reindex.

Semua query parametrik menggunakan bind params (sqlalchemy text + :param).
Cache via st.cache_data dengan TTL 10 menit.
"""

import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
load_dotenv(Path(__file__).parent.parent / ".env", override=True)

_HOST = os.getenv("POSTGRES_HOST", "localhost")
_PORT = os.getenv("POSTGRES_PORT", "5433")
_DB   = os.getenv("POSTGRES_DB",   "datawarehouse")
_USER = os.getenv("POSTGRES_USER", "dwuser")
_PASS = os.getenv("POSTGRES_PASSWORD", "")

DB_URL = f"postgresql+psycopg2://{_USER}:{_PASS}@{_HOST}:{_PORT}/{_DB}"

# Info koneksi publik (tanpa password) untuk expander Koneksi
CONN_INFO = {
    "host":     _HOST,
    "port":     _PORT,
    "database": _DB,
    "user":     _USER,
}


@st.cache_resource
def get_engine():
    """Buat SQLAlchemy engine sekali, di-cache seumur sesi."""
    return create_engine(DB_URL, pool_pre_ping=True)


def _query(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Eksekusi query dan kembalikan DataFrame. Raise dengan pesan jelas jika gagal."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            return pd.read_sql(text(sql), conn, params=params or {})
    except OperationalError as e:
        st.error(
            f"Tidak dapat terhubung ke database PostgreSQL "
            f"({_HOST}:{_PORT}/{_DB}). "
            f"Pastikan server berjalan dan konfigurasi .env sudah benar.\n\n"
            f"Detail: {e}"
        )
        st.stop()
    except SQLAlchemyError as e:
        st.error(f"Query gagal: {e}")
        st.stop()


# ---------------------------------------------------------------------------
# KPI
# ---------------------------------------------------------------------------
@st.cache_data(ttl=600)
def get_kpi_total(tahun: list[int] | None = None,
                  kategori: list[str] | None = None,
                  kota: list[str] | None = None,
                  saluran: list[str] | None = None) -> pd.DataFrame:
    """
    KPI aggregat dengan filter opsional.
    Measure: Total Revenue, Total Transaksi, AOV, Total Qty.
    """
    where, params = _build_where(tahun, kategori, kota, saluran)
    sql = f"""
        SELECT
            SUM(fp.total_harga)             AS total_revenue,
            COUNT(*)                        AS total_transaksi,
            ROUND(AVG(fp.total_harga), 0)   AS aov,
            SUM(fp.qty)                     AS total_qty
        FROM fact_penjualan fp
        JOIN dim_tanggal   dt  ON dt.tanggal_key   = fp.tanggal_key
        JOIN dim_produk    dp  ON dp.produk_key    = fp.produk_key
        JOIN dim_pelanggan dpl ON dpl.pelanggan_key= fp.pelanggan_key
        JOIN dim_saluran   ds  ON ds.saluran_key   = fp.saluran_key
        {where}
    """
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_kpi_per_bulan(tahun: list[int] | None = None,
                      kategori: list[str] | None = None,
                      kota: list[str] | None = None,
                      saluran: list[str] | None = None) -> pd.DataFrame:
    """Revenue bulanan dengan kolom MoM %."""
    where, params = _build_where(tahun, kategori, kota, saluran)
    sql = f"""
        WITH bulanan AS (
            SELECT
                dt.tahun, dt.bulan, dt.nama_bulan,
                SUM(fp.total_harga)         AS revenue,
                COUNT(*)                    AS transaksi,
                ROUND(AVG(fp.total_harga),0) AS aov
            FROM fact_penjualan fp
            JOIN dim_tanggal   dt  ON dt.tanggal_key    = fp.tanggal_key
            JOIN dim_produk    dp  ON dp.produk_key     = fp.produk_key
            JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
            JOIN dim_saluran   ds  ON ds.saluran_key    = fp.saluran_key
            {where}
            GROUP BY dt.tahun, dt.bulan, dt.nama_bulan
        )
        SELECT *,
            LAG(revenue) OVER (ORDER BY tahun, bulan) AS revenue_bulan_lalu,
            CASE
                WHEN LAG(revenue) OVER (ORDER BY tahun, bulan) IS NULL
                  OR LAG(revenue) OVER (ORDER BY tahun, bulan) = 0 THEN NULL
                ELSE ROUND(
                    (revenue - LAG(revenue) OVER (ORDER BY tahun, bulan)) * 100.0
                    / LAG(revenue) OVER (ORDER BY tahun, bulan), 2)
            END AS mom_pct
        FROM bulanan
        ORDER BY tahun, bulan
    """
    return _query(sql, params)


# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------
@st.cache_data(ttl=600)
def get_revenue_kategori(tahun: list[int] | None = None,
                         kota: list[str] | None = None,
                         saluran: list[str] | None = None) -> pd.DataFrame:
    where, params = _build_where(tahun, None, kota, saluran)
    sql = f"""
        SELECT dp.kategori,
               SUM(fp.total_harga)          AS revenue,
               COUNT(*)                     AS transaksi,
               SUM(fp.qty)                  AS qty
        FROM fact_penjualan fp
        JOIN dim_tanggal   dt  ON dt.tanggal_key    = fp.tanggal_key
        JOIN dim_produk    dp  ON dp.produk_key     = fp.produk_key
        JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
        JOIN dim_saluran   ds  ON ds.saluran_key    = fp.saluran_key
        {where}
        GROUP BY dp.kategori
        ORDER BY revenue DESC
    """
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_top_produk(n: int = 10,
                   tahun: list[int] | None = None,
                   kategori: list[str] | None = None,
                   kota: list[str] | None = None,
                   saluran: list[str] | None = None) -> pd.DataFrame:
    where, params = _build_where(tahun, kategori, kota, saluran)
    sql = f"""
        SELECT dp.nama_produk, dp.kategori,
               SUM(fp.total_harga)          AS revenue,
               COUNT(*)                     AS transaksi,
               SUM(fp.qty)                  AS qty
        FROM fact_penjualan fp
        JOIN dim_tanggal   dt  ON dt.tanggal_key    = fp.tanggal_key
        JOIN dim_produk    dp  ON dp.produk_key     = fp.produk_key
        JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
        JOIN dim_saluran   ds  ON ds.saluran_key    = fp.saluran_key
        {where}
        GROUP BY dp.nama_produk, dp.kategori
        ORDER BY revenue DESC
        LIMIT :n
    """
    params["n"] = n
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_revenue_saluran(tahun: list[int] | None = None,
                        kategori: list[str] | None = None,
                        kota: list[str] | None = None) -> pd.DataFrame:
    where, params = _build_where(tahun, kategori, kota, None)
    sql = f"""
        SELECT ds.saluran,
               SUM(fp.total_harga)                                        AS revenue,
               COUNT(*)                                                   AS transaksi,
               ROUND(SUM(fp.total_harga)*100.0/SUM(SUM(fp.total_harga)) OVER(), 2) AS pct_revenue
        FROM fact_penjualan fp
        JOIN dim_tanggal   dt  ON dt.tanggal_key    = fp.tanggal_key
        JOIN dim_produk    dp  ON dp.produk_key     = fp.produk_key
        JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
        JOIN dim_saluran   ds  ON ds.saluran_key    = fp.saluran_key
        {where}
        GROUP BY ds.saluran
        ORDER BY revenue DESC
    """
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_heatmap_hari_bulan(tahun: list[int] | None = None,
                           kategori: list[str] | None = None,
                           saluran: list[str] | None = None) -> pd.DataFrame:
    where, params = _build_where(tahun, kategori, None, saluran)
    sql = f"""
        SELECT dt.nama_hari, dt.bulan, dt.nama_bulan,
               COUNT(*) AS transaksi
        FROM fact_penjualan fp
        JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
        JOIN dim_produk  dp ON dp.produk_key  = fp.produk_key
        JOIN dim_saluran ds ON ds.saluran_key = fp.saluran_key
        {where}
        GROUP BY dt.nama_hari, dt.bulan, dt.nama_bulan
        ORDER BY dt.bulan
    """
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_revenue_kota(tahun: list[int] | None = None,
                     kategori: list[str] | None = None,
                     saluran: list[str] | None = None) -> pd.DataFrame:
    where, params = _build_where(tahun, kategori, None, saluran)
    sql = f"""
        SELECT dpl.kota,
               SUM(fp.total_harga)         AS revenue,
               COUNT(*)                    AS transaksi
        FROM fact_penjualan fp
        JOIN dim_tanggal   dt  ON dt.tanggal_key    = fp.tanggal_key
        JOIN dim_produk    dp  ON dp.produk_key     = fp.produk_key
        JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
        JOIN dim_saluran   ds  ON ds.saluran_key    = fp.saluran_key
        {where}
        GROUP BY dpl.kota
        ORDER BY revenue DESC
    """
    return _query(sql, params)


@st.cache_data(ttl=600)
def get_insight_data() -> pd.DataFrame:
    """Angka untuk panel Insight Bisnis — tidak difilter, selalu seluruh data."""
    return _query("SELECT * FROM vw_insight_data")


@st.cache_data(ttl=600)
def get_filter_options() -> dict:
    """Daftar nilai unik untuk widget slicer."""
    tahun    = _query("SELECT DISTINCT tahun    FROM dim_tanggal   ORDER BY tahun")
    kategori = _query("SELECT DISTINCT kategori FROM dim_produk    ORDER BY kategori")
    kota     = _query("SELECT DISTINCT kota     FROM dim_pelanggan ORDER BY kota")
    saluran  = _query("SELECT DISTINCT saluran  FROM dim_saluran   ORDER BY saluran")
    return {
        "tahun":    tahun["tahun"].tolist(),
        "kategori": kategori["kategori"].tolist(),
        "kota":     kota["kota"].tolist(),
        "saluran":  saluran["saluran"].tolist(),
    }


# ---------------------------------------------------------------------------
# Helper: bangun klausa WHERE dari filter
# ---------------------------------------------------------------------------
def _build_where(
    tahun:    list[int] | None,
    kategori: list[str] | None,
    kota:     list[str] | None,
    saluran:  list[str] | None,
) -> tuple[str, dict]:
    """
    Bangun klausa WHERE dan dict params untuk query parametrik.
    Menggunakan ANY(:array) agar tetap bind params, bukan f-string nilai.
    """
    conditions = []
    params: dict = {}

    if tahun:
        conditions.append("dt.tahun = ANY(:tahun)")
        params["tahun"] = tahun

    if kategori:
        conditions.append("dp.kategori = ANY(:kategori)")
        params["kategori"] = kategori

    if kota:
        conditions.append("dpl.kota = ANY(:kota)")
        params["kota"] = kota

    if saluran:
        conditions.append("ds.saluran = ANY(:saluran)")
        params["saluran"] = saluran

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    return where, params
