"""Read-only parameterized queries for the MSC dashboard."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)

_HOST = os.getenv("POSTGRES_HOST", "localhost")
_PORT = os.getenv("POSTGRES_PORT", "5433")
_DB = os.getenv("POSTGRES_DB", "datawarehouse")
_USER = os.getenv("POSTGRES_USER", "dwuser")
_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
CONN_INFO = {"host": _HOST, "port": _PORT, "database": _DB, "user": _USER}

FILTER_COLUMNS = {
    "months": "d.bulan",
    "countries": "d.destination_country",
    "categories": "d.category",
    "statuses": "d.status",
    "vessels": "d.vessel_name",
}


@st.cache_resource
def get_engine():
    url = URL.create(
        "postgresql+psycopg2",
        username=_USER,
        password=_PASSWORD,
        host=_HOST,
        port=int(_PORT),
        database=_DB,
    )
    return create_engine(url, pool_pre_ping=True)


def _query(sql: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
    try:
        with get_engine().connect() as connection:
            return pd.read_sql(text(sql), connection, params=params or {})
    except OperationalError as error:
        st.error(f"Tidak dapat terhubung ke PostgreSQL {_HOST}:{_PORT}/{_DB}. Detail: {error}")
        st.stop()
    except SQLAlchemyError as error:
        st.error(f"Query dashboard gagal: {error}")
        st.stop()


def _filters(filters: dict[str, list[Any]] | None) -> tuple[str, dict[str, Any]]:
    if filters is None:
        return "", {}
    conditions: list[str] = []
    params: dict[str, Any] = {}
    for key, column in FILTER_COLUMNS.items():
        selected = filters.get(key)
        if selected is None:
            continue
        if not selected:
            conditions.append("FALSE")
        else:
            conditions.append(f"{column} = ANY(:{key})")
            params[key] = selected
    return ("WHERE " + " AND ".join(conditions)) if conditions else "", params


@st.cache_data(ttl=600)
def get_filter_options() -> dict[str, list[Any]]:
    months = _query("SELECT DISTINCT bulan FROM vw_shipment_detail ORDER BY bulan")
    countries = _query("SELECT DISTINCT destination_country FROM vw_shipment_detail ORDER BY destination_country")
    categories = _query("SELECT DISTINCT category FROM vw_shipment_detail ORDER BY category")
    statuses = _query("SELECT DISTINCT status FROM vw_shipment_detail ORDER BY status")
    vessels = _query("SELECT DISTINCT vessel_name FROM vw_shipment_detail ORDER BY vessel_name")
    return {
        "months": months["bulan"].astype(int).tolist(),
        "countries": countries["destination_country"].dropna().tolist(),
        "categories": categories["category"].dropna().tolist(),
        "statuses": statuses["status"].dropna().tolist(),
        "vessels": vessels["vessel_name"].dropna().tolist(),
    }


@st.cache_data(ttl=600)
def get_kpis(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT COUNT(*) AS shipment_count,
               COALESCE(SUM(d.qty_ton), 0) AS total_qty_ton,
               COALESCE(SUM(d.total_nilai), 0) AS total_nilai,
               ROUND(100.0 * COUNT(*) FILTER (WHERE d.is_ontime IS TRUE) /
                     NULLIF(COUNT(*) FILTER (WHERE d.is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct,
               ROUND(AVG(d.delay_hari) FILTER (WHERE d.delay_hari IS NOT NULL), 2) AS avg_delay_days
        FROM vw_shipment_detail d {where}
    """, params)


@st.cache_data(ttl=600)
def get_monthly(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.tahun, d.bulan, d.nama_bulan, COUNT(*) AS shipment_count,
               SUM(d.qty_ton) AS qty_ton, SUM(d.total_nilai) AS total_nilai,
               ROUND(AVG(d.delay_hari) FILTER (WHERE d.delay_hari IS NOT NULL), 2) AS avg_delay_days
        FROM vw_shipment_detail d {where}
        GROUP BY d.tahun, d.bulan, d.nama_bulan ORDER BY d.tahun, d.bulan
    """, params)


@st.cache_data(ttl=600)
def get_destinations(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.destination_country, COUNT(*) AS shipment_count,
               SUM(d.qty_ton) AS qty_ton, SUM(d.total_nilai) AS total_nilai
        FROM vw_shipment_detail d {where}
        GROUP BY d.destination_country ORDER BY qty_ton DESC
    """, params)


@st.cache_data(ttl=600)
def get_categories(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.category, SUM(d.qty_ton) AS qty_ton, SUM(d.total_nilai) AS total_nilai,
               COUNT(*) AS shipment_count
        FROM vw_shipment_detail d {where}
        GROUP BY d.category ORDER BY qty_ton DESC
    """, params)


@st.cache_data(ttl=600)
def get_products(filters: dict[str, list[Any]], limit: int = 12) -> pd.DataFrame:
    where, params = _filters(filters)
    params["row_limit"] = limit
    return _query(f"""
        SELECT d.category, d.product_name, SUM(d.qty_ton) AS qty_ton,
               SUM(d.total_nilai) AS total_nilai, COUNT(*) AS shipment_count
        FROM vw_shipment_detail d {where}
        GROUP BY d.category, d.product_name
        ORDER BY qty_ton DESC LIMIT :row_limit
    """, params)


@st.cache_data(ttl=600)
def get_statuses(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.status, COUNT(*) AS shipment_count
        FROM vw_shipment_detail d {where}
        GROUP BY d.status ORDER BY shipment_count DESC
    """, params)


@st.cache_data(ttl=600)
def get_vessels(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.vessel_name, COUNT(*) AS shipment_count,
               ROUND(AVG(d.delay_hari) FILTER (WHERE d.delay_hari IS NOT NULL), 2) AS avg_delay_days,
               ROUND(100.0 * COUNT(*) FILTER (WHERE d.is_ontime IS TRUE) /
                     NULLIF(COUNT(*) FILTER (WHERE d.is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct
        FROM vw_shipment_detail d {where}
        GROUP BY d.vessel_name ORDER BY avg_delay_days DESC NULLS LAST
    """, params)


@st.cache_data(ttl=600)
def get_route_heatmap(filters: dict[str, list[Any]]) -> pd.DataFrame:
    where, params = _filters(filters)
    return _query(f"""
        SELECT d.origin_city, d.destination_country,
               ROUND(AVG(d.delay_hari) FILTER (WHERE d.delay_hari IS NOT NULL), 2) AS avg_delay_days,
               COUNT(*) FILTER (WHERE d.delay_hari IS NOT NULL) AS completed_shipments
        FROM vw_shipment_detail d {where}
        GROUP BY d.origin_city, d.destination_country
    """, params)


@st.cache_data(ttl=600)
def get_insights(filters: dict[str, list[Any]]) -> dict[str, pd.DataFrame]:
    where, params = _filters(filters)
    route_where = f"{where} AND d.delay_hari IS NOT NULL" if where else "WHERE d.delay_hari IS NOT NULL"
    destination = _query(f"""
        SELECT destination_country, SUM(qty_ton) AS qty_ton,
               ROUND(100.0 * SUM(qty_ton) / NULLIF(SUM(SUM(qty_ton)) OVER (), 0), 2) AS volume_share_pct
        FROM vw_shipment_detail d {where}
        GROUP BY destination_country ORDER BY qty_ton DESC LIMIT 1
    """, params)
    category = _query(f"""
        SELECT category, SUM(qty_ton) AS qty_ton,
               ROUND(100.0 * SUM(qty_ton) / NULLIF(SUM(SUM(qty_ton)) OVER (), 0), 2) AS volume_share_pct
        FROM vw_shipment_detail d {where}
        GROUP BY category ORDER BY qty_ton DESC LIMIT 1
    """, params)
    route = _query(f"""
        SELECT origin_city, destination_country, AVG(delay_hari) AS avg_delay_days,
               COUNT(*) AS shipment_count
         FROM vw_shipment_detail d {route_where}
        GROUP BY origin_city, destination_country HAVING COUNT(*) >= 2
        ORDER BY avg_delay_days DESC LIMIT 1
    """, params)
    return {"destination": destination, "category": category, "route": route}


@st.cache_data(ttl=600)
def get_detail(filters: dict[str, list[Any]], limit: int = 30) -> pd.DataFrame:
    where, params = _filters(filters)
    params["row_limit"] = limit
    return _query(f"""
        SELECT shipment_id, shipment_date, customer_name, product_name, category,
               qty_ton, unit_price, total_nilai, vessel_name, origin_port,
               destination_port, destination_country, status, delay_hari
        FROM vw_shipment_detail d {where}
        ORDER BY shipment_date DESC, shipment_id LIMIT :row_limit
    """, params)


@st.cache_data(ttl=600)
def get_model_counts() -> pd.DataFrame:
    return _query("""
        SELECT 'clean_data' AS table_name, COUNT(*) AS row_count FROM clean_data
        UNION ALL SELECT 'fact_shipment', COUNT(*) FROM fact_shipment
        UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
        UNION ALL SELECT 'dim_customer', COUNT(*) FROM dim_customer
        UNION ALL SELECT 'dim_product', COUNT(*) FROM dim_product
        UNION ALL SELECT 'dim_vessel', COUNT(*) FROM dim_vessel
        UNION ALL SELECT 'dim_origin_port', COUNT(*) FROM dim_origin_port
        UNION ALL SELECT 'dim_destination_port', COUNT(*) FROM dim_destination_port
        UNION ALL SELECT 'dim_status', COUNT(*) FROM dim_status
        UNION ALL SELECT 'dim_packaging', COUNT(*) FROM dim_packaging
        ORDER BY table_name
    """)
