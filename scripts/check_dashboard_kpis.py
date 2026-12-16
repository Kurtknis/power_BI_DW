"""Reconcile dashboard KPI values with clean_data and fact_shipment."""

from __future__ import annotations

import math
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)
LOG_FILE = ROOT / "logs/dashboard_check.txt"


def main() -> None:
    engine = create_engine(URL.create(
        "postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "dwuser"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        database=os.getenv("POSTGRES_DB", "datawarehouse"),
    ))
    queries = {
        "clean_data": """
            SELECT COUNT(*) AS shipments, SUM(qty_ton) AS qty_ton, SUM(total_nilai) AS total_nilai,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE is_ontime IS TRUE) /
                         NULLIF(COUNT(*) FILTER (WHERE is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct,
                   ROUND(AVG(delay_hari) FILTER (WHERE delay_hari IS NOT NULL), 2) AS avg_delay_days
            FROM clean_data
        """,
        "fact_shipment": """
            SELECT COUNT(*) AS shipments, SUM(qty_ton) AS qty_ton, SUM(total_nilai) AS total_nilai,
                   ROUND(100.0 * COUNT(*) FILTER (WHERE is_ontime IS TRUE) /
                         NULLIF(COUNT(*) FILTER (WHERE is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct,
                   ROUND(AVG(delay_hari) FILTER (WHERE delay_hari IS NOT NULL), 2) AS avg_delay_days
            FROM fact_shipment
        """,
        "dashboard_view": """
            SELECT shipment_count AS shipments, total_qty_ton AS qty_ton,
                   total_nilai_indikatif AS total_nilai, ontime_rate_pct, avg_delay_days
            FROM vw_kpi_total
        """,
    }
    results: dict[str, dict[str, float]] = {}
    with engine.connect() as connection:
        for name, query in queries.items():
            results[name] = pd.read_sql(text(query), connection).iloc[0].to_dict()
    baseline = results["clean_data"]
    checks: dict[str, bool] = {}
    for layer in ["fact_shipment", "dashboard_view"]:
        checks[f"{layer}_shipment_count"] = baseline["shipments"] == results[layer]["shipments"]
        checks[f"{layer}_qty_ton"] = math.isclose(baseline["qty_ton"], results[layer]["qty_ton"], rel_tol=0, abs_tol=0.001)
        checks[f"{layer}_total_nilai"] = math.isclose(baseline["total_nilai"], results[layer]["total_nilai"], rel_tol=0, abs_tol=0.01)
        checks[f"{layer}_ontime_rate_pct"] = math.isclose(float(baseline["ontime_rate_pct"]), float(results[layer]["ontime_rate_pct"]), rel_tol=0, abs_tol=0.01)
        checks[f"{layer}_avg_delay_days"] = math.isclose(float(baseline["avg_delay_days"]), float(results[layer]["avg_delay_days"]), rel_tol=0, abs_tol=0.01)
    lines = [
        "DASHBOARD KPI RECONCILIATION",
        "All monetary measures are source nominal units; currency is unspecified.",
        f"clean_data: {results['clean_data']}",
        f"fact_shipment: {results['fact_shipment']}",
        f"vw_kpi_total: {results['dashboard_view']}",
        f"checks: {checks}",
        f"all_passed: {all(checks.values())}",
    ]
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    if not all(checks.values()):
        raise SystemExit("Dashboard KPI reconciliation failed")


if __name__ == "__main__":
    main()
