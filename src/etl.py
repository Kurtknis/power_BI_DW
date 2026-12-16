"""Vectorized MSC shipment ETL: raw CSV -> clean_data."""

from __future__ import annotations

import io
import os
import time
from datetime import datetime
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import psycopg2
from dotenv import load_dotenv
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)

INPUT_CSV = ROOT / "data_kotor_ekspor_impor_msc.csv"
DDL_FILE = ROOT / "sql/01_clean_data_ddl.sql"
LOG_FILE = ROOT / "logs/etl_report.txt"
REJECTED_FILE = ROOT / "logs/rejected_rows.csv"
MISSING_TOKENS = {"", "-", "n/a", "na", "nan", "null", "none"}
MONTHS_ID = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4,
    "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
    "september": 9, "oktober": 10, "november": 11, "desember": 12,
}
MONTH_NAMES_ID = {
    1: "Januari", 2: "Februari", 3: "Maret", 4: "April",
    5: "Mei", 6: "Juni", 7: "Juli", 8: "Agustus",
    9: "September", 10: "Oktober", 11: "November", 12: "Desember",
}
DAY_NAMES_ID = {
    0: "Senin", 1: "Selasa", 2: "Rabu", 3: "Kamis",
    4: "Jumat", 5: "Sabtu", 6: "Minggu",
}
DAY_LOOKUP = {name.casefold(): number for number, name in DAY_NAMES_ID.items()}
CATEGORY_ALIASES = {
    "charcoal": "Arang", "arang": "Arang",
    "sawit": "Sawit", "kelapa sawit": "Sawit",
    "karet": "Karet", "rubber": "Karet",
    "coffee": "Kopi", "kopi": "Kopi",
    "kayu": "Kayu", "wood": "Kayu",
    "nikel": "Nikel", "nickel": "Nikel",
    "batubara": "Batubara", "coal": "Batubara",
    "cocoa": "Kakao", "kakao": "Kakao",
    "rotan": "Rotan", "rattan": "Rotan",
    "rempah": "Rempah", "spice": "Rempah", "spices": "Rempah",
    "tekstil": "Tekstil", "textile": "Tekstil",
}
CATEGORY_NAMES = sorted(set(CATEGORY_ALIASES.values()))
STATUS_ALIASES = {
    "docked": "Docked", "delivered": "Delivered",
    "delayed": "Delayed", "terlambat": "Delayed",
    "in transit": "In Transit",
}


def get_connection() -> psycopg2.extensions.connection:
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "datawarehouse"),
        user=os.getenv("POSTGRES_USER", "dwuser"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
    )


def extract(path: Path = INPUT_CSV) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype="string", keep_default_na=False)
    frame.insert(0, "_source_row", np.arange(2, len(frame) + 2))
    for column in frame.columns:
        if column != "_source_row":
            value = frame[column].astype("string").str.strip()
            frame[column] = value.mask(value.str.casefold().isin(MISSING_TOKENS))
    return frame


def normalize_text(values: pd.Series) -> pd.Series:
    return (
        values.astype("string").str.normalize("NFKD")
        .str.encode("ascii", errors="ignore").str.decode("ascii")
        .str.casefold().str.strip().str.replace(r"\s+", " ", regex=True)
    )


def parse_date_candidates(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    text = values.astype("string").str.strip()
    dmy = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    mdy = dmy.copy()

    iso_timestamp = text.str.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}$", na=False)
    iso_date = text.str.match(r"^\d{4}-\d{2}-\d{2}$", na=False)
    iso_mask = iso_timestamp | iso_date
    iso_values = pd.to_datetime(text.where(iso_mask).str.slice(0, 10), format="%Y-%m-%d", errors="coerce")
    dmy = dmy.fillna(iso_values)
    mdy = mdy.fillna(iso_values)

    for separator, pattern in [("/", r"^\d{1,2}/\d{1,2}/\d{4}$"), ("-", r"^\d{1,2}-\d{1,2}-\d{4}$")]:
        mask = text.str.match(pattern, na=False) & dmy.isna() & mdy.isna()
        dmy_format = f"%d{separator}%m{separator}%Y"
        mdy_format = f"%m{separator}%d{separator}%Y"
        dmy = dmy.fillna(pd.to_datetime(text.where(mask), format=dmy_format, errors="coerce"))
        mdy = mdy.fillna(pd.to_datetime(text.where(mask), format=mdy_format, errors="coerce"))

    named_mask = text.str.match(r"^\d{1,2}\s+[A-Za-z]+\s+\d{4}$", na=False) & dmy.isna() & mdy.isna()
    normalized = normalize_text(text.where(named_mask))
    for month_name, month_number in MONTHS_ID.items():
        normalized = normalized.str.replace(rf"\b{month_name}\b", f"{month_number:02d}", regex=True)
    parts = normalized.str.extract(r"^(\d{1,2})\s+(\d{1,2})\s+(\d{4})$")
    named_dates = pd.to_datetime(
        parts[2] + "-" + parts[1].str.zfill(2) + "-" + parts[0].str.zfill(2),
        format="%Y-%m-%d", errors="coerce",
    )
    dmy = dmy.fillna(named_dates)
    mdy = mdy.fillna(named_dates)
    return dmy, mdy


def _unique_date_options(first: pd.Series, second: pd.Series) -> list[pd.Series]:
    return [first, second.mask(second.eq(first))]


def resolve_voyage_dates(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    result = frame.copy()
    date_columns = ["etd", "eta", "docking_date"]
    candidates = {column: parse_date_candidates(result[column]) for column in date_columns}
    options = {column: _unique_date_options(*candidates[column]) for column in date_columns}
    combinations: list[tuple[pd.Series, pd.Series, pd.Series, pd.Series]] = []
    valid_count = pd.Series(0, index=result.index, dtype="int8")
    for etd_choice, eta_choice, dock_choice in product(range(2), repeat=3):
        etd_value = options["etd"][etd_choice]
        eta_value = options["eta"][eta_choice]
        dock_value = options["docking_date"][dock_choice]
        complete = etd_value.notna() & eta_value.notna() & dock_value.notna()
        ordered = complete & etd_value.le(eta_value) & eta_value.le(dock_value)
        combinations.append((etd_value, eta_value, dock_value, ordered))
        valid_count += ordered.astype("int8")

    for column in date_columns:
        first, second = candidates[column]
        result[column] = first.fillna(second)
    uniquely_resolved = valid_count.eq(1)
    for etd_value, eta_value, dock_value, valid in combinations:
        selected = valid & uniquely_resolved
        result.loc[selected, "etd"] = etd_value.loc[selected]
        result.loc[selected, "eta"] = eta_value.loc[selected]
        result.loc[selected, "docking_date"] = dock_value.loc[selected]

    complete_dates = pd.concat(
        [(options[column][0].notna() | options[column][1].notna()) for column in date_columns],
        axis=1,
    ).all(axis=1)
    ambiguous_dates = pd.concat(
        [
            candidates[column][0].notna()
            & candidates[column][1].notna()
            & candidates[column][0].ne(candidates[column][1])
            for column in date_columns
        ],
        axis=1,
    ).any(axis=1)
    stats = {
        "voyage_unique_sequence": int((complete_dates & uniquely_resolved & ambiguous_dates).sum()),
        "voyage_unresolved_ambiguous": int((complete_dates & valid_count.gt(1) & ambiguous_dates).sum()),
        "voyage_invalid_order": int((complete_dates & valid_count.eq(0)).sum()),
        "voyage_incomplete": int((~complete_dates).sum()),
        "eta_before_etd_assumed": int((result["eta"] < result["etd"]).sum()),
        "docking_before_eta_assumed": int((result["docking_date"] < result["eta"]).sum()),
    }
    return result, stats


def fuzzy_standardize(
    values: pd.Series, canonical_values: list[str], threshold: int = 90
) -> tuple[pd.Series, int]:
    observed = values.dropna().unique().tolist()
    if not observed or not canonical_values:
        return values, 0
    scores = process.cdist(observed, canonical_values, scorer=fuzz.ratio)
    best_indices = scores.argmax(axis=1)
    best_scores = scores.max(axis=1)
    lookup = {
        value: canonical_values[index] if score >= threshold else value
        for value, index, score in zip(observed, best_indices, best_scores, strict=True)
    }
    changed = values.notna() & values.ne(values.map(lookup))
    return values.map(lookup), int(changed.sum())


def _potential_value(frame: pd.DataFrame) -> float:
    quantity = pd.to_numeric(frame.get("qty"), errors="coerce")
    price = pd.to_numeric(frame.get("unit_price"), errors="coerce")
    value = (quantity * price).sum(min_count=1)
    return float(value) if pd.notna(value) else 0.0


def _record_step(
    records: list[dict[str, Any]], name: str, before: pd.DataFrame,
    after: pd.DataFrame, affected: int, started: float, detail: str = "",
) -> None:
    records.append({
        "name": name,
        "before": len(before),
        "affected": affected,
        "after": len(after),
        "value_impact": _potential_value(before) - _potential_value(after),
        "seconds": time.perf_counter() - started,
        "detail": detail,
    })


def transform(source: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    records: list[dict[str, Any]] = []
    raw = source.copy()
    frame = source.copy()
    for source_column in ["day_name", "month_name", "quarter", "year"]:
        frame[f"_source_{source_column}"] = frame[source_column]

    duplicate_identical = frame.duplicated(subset=[column for column in source.columns if column != "_source_row"])
    duplicate_rows = frame.loc[duplicate_identical].copy()
    started = time.perf_counter()
    before = frame.copy()
    frame = frame.loc[~duplicate_identical].copy()
    _record_step(records, "Buang duplikat identik", before, frame, int(duplicate_identical.sum()), started)

    nonempty_id = frame["shipment_id"].notna()
    duplicate_id = nonempty_id & frame["shipment_id"].duplicated(keep="first")
    duplicate_id_rows = frame.loc[duplicate_id].copy()
    started = time.perf_counter()
    before = frame.copy()
    frame = frame.loc[~duplicate_id].copy()
    _record_step(records, "Buang shipment_id berulang", before, frame, int(duplicate_id.sum()), started)

    for column in ["shipment_date", "etd", "eta", "docking_date"]:
        frame[column] = frame[column].astype("string").str.strip()
    started = time.perf_counter()
    before = frame.copy()
    ship_dmy, ship_mdy = parse_date_candidates(frame["shipment_date"])
    month_hint = normalize_text(frame["month_name"]).map(MONTHS_ID)
    day_hint = normalize_text(frame["day_name"]).map(DAY_LOOKUP)
    month_score_dmy = ship_dmy.dt.month.eq(month_hint).fillna(False).astype("int8")
    month_score_mdy = ship_mdy.dt.month.eq(month_hint).fillna(False).astype("int8")
    day_score_dmy = ship_dmy.dt.dayofweek.eq(day_hint).fillna(False).astype("int8")
    day_score_mdy = ship_mdy.dt.dayofweek.eq(day_hint).fillna(False).astype("int8")
    score_dmy = month_score_dmy + day_score_dmy
    score_mdy = month_score_mdy + day_score_mdy
    ambiguous_shipment = ship_dmy.notna() & ship_mdy.notna() & ship_dmy.ne(ship_mdy)
    choose_mdy = score_mdy.gt(score_dmy)
    resolved_by_hint = ambiguous_shipment & score_mdy.ne(score_dmy)
    frame["shipment_date"] = ship_dmy.where(~choose_mdy, ship_mdy).fillna(ship_mdy)
    frame, voyage_stats = resolve_voyage_dates(frame)
    _record_step(
        records, "Parse dan resolusi tanggal", before, frame,
        int(resolved_by_hint.sum()) + voyage_stats["voyage_unique_sequence"], started,
        f"shipment_date via day/month={int(resolved_by_hint.sum())}; "
        f"fallback ambiguity shipment={int((ambiguous_shipment & ~resolved_by_hint).sum())}; "
        f"voyage sequence unique={voyage_stats['voyage_unique_sequence']}; "
        f"voyage ambiguous={voyage_stats['voyage_unresolved_ambiguous']}; "
        f"invalid order={voyage_stats['voyage_invalid_order']}; "
        f"incomplete={voyage_stats['voyage_incomplete']}",
    )

    started = time.perf_counter()
    before = frame.copy()
    frame["qty"] = pd.to_numeric(frame["qty"], errors="coerce")
    frame["unit_price"] = pd.to_numeric(frame["unit_price"], errors="coerce")
    _record_step(records, "Parse measure numerik", before, frame, int(frame[["qty", "unit_price"]].isna().any(axis=1).sum()), started)

    started = time.perf_counter()
    before = frame.copy()
    frame["unit_asli"] = frame["unit"]
    unit_key = normalize_text(frame["unit"])
    frame["unit"] = np.select(
        [unit_key.isin(["ton", "mt"]), unit_key.eq("kg")],
        ["ton", "kg"], default="unknown",
    )
    frame["qty_asli"] = frame["qty"]
    frame["qty_ton"] = np.where(frame["unit"].eq("kg"), frame["qty"] / 1000, frame["qty"])
    _record_step(records, "Standarisasi unit dan qty_ton", before, frame, int(frame["unit"].ne(unit_key).sum()), started, "MT/ton=ton; kg/1000=ton")

    started = time.perf_counter()
    before = frame.copy()
    text_columns = ["customer_name", "product_name", "category", "packaging", "customer_type", "membership_status", "shipping_line", "origin_port", "origin_city", "destination_port", "destination_country", "vessel_name", "status"]
    for column in text_columns:
        frame[column] = frame[column].astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    customer_key = normalize_text(frame["customer_name"])
    customer_key = customer_key.str.replace(r"^p\.?\s*t\.?\s*", "pt ", regex=True).str.replace(r"^c\.?\s*v\.?\s*", "cv ", regex=True)
    frame["customer_name"] = customer_key.str.title().str.replace(r"^Pt\b", "PT", regex=True).str.replace(r"^Cv\b", "CV", regex=True)
    type_key = normalize_text(frame["customer_type"])
    frame["customer_type"] = type_key.map({"buyer": "Buyer", "importer": "Importer", "exporter": "Exporter", "eksportir": "Exporter"})
    frame["shipping_line"] = "Mediterranean Shipping Company (MSC)"
    category_key = normalize_text(frame["category"])
    frame["category"] = category_key.map(CATEGORY_ALIASES)
    frame["category"], fuzzy_category_count = fuzzy_standardize(frame["category"], CATEGORY_NAMES, 90)
    port_aliases = {
        "balikpapan": "Balikpapan", "bitung": "Bitung", "tanjung priok": "Tanjung Priok",
        "tg priok": "Tanjung Priok", "tg. priok": "Tanjung Priok", "panjang": "Panjang",
        "pelabuhan panjang": "Panjang", "makassar": "Makassar", "belawan": "Belawan",
        "dumai": "Dumai", "tanjung emas": "Tanjung Emas", "tg emas": "Tanjung Emas",
        "tanjung perak": "Tanjung Perak", "tg perak": "Tanjung Perak",
    }
    origin_port_key = normalize_text(frame["origin_port"])
    frame["origin_port"] = origin_port_key.map(port_aliases).fillna(frame["origin_port"].str.title())
    port_values = sorted(set(port_aliases.values()))
    frame["origin_port"], fuzzy_port_count = fuzzy_standardize(frame["origin_port"], port_values, 92)
    frame["origin_city"] = frame["origin_city"].str.title()
    frame["destination_port"] = frame["destination_port"].str.title()
    frame["destination_country"] = frame["destination_country"].str.title()
    frame["vessel_name"] = frame["vessel_name"].str.title().str.replace(r"^Msc\b", "MSC", regex=True)
    frame["packaging"] = frame["packaging"].str.title()
    frame["status"] = normalize_text(frame["status"]).map(STATUS_ALIASES)
    frame["membership_status"] = normalize_text(frame["membership_status"]).str.title()
    frame["customer_id"] = frame["customer_id"].fillna("UNKNOWN")
    frame["product_id"] = frame["product_id"].fillna("UNKNOWN")
    frame["vessel_id"] = frame["vessel_id"].fillna("UNKNOWN")
    for key, column in [("customer_id", "customer_name"), ("product_id", "product_name"), ("product_id", "category")]:
        known_key = frame[key].ne("UNKNOWN")
        known_rows = frame.loc[known_key]
        mode_values = known_rows.groupby(key, dropna=False)[column].transform(
            lambda values: values.mode().iloc[0] if not values.mode().empty else pd.NA
        )
        frame.loc[known_key, column] = known_rows[column].fillna(mode_values)
    frame["customer_type"] = frame["customer_type"].fillna("Tidak Diketahui")
    frame["customer_name"] = frame["customer_name"].fillna("Tidak Diketahui")
    frame["product_name"] = frame["product_name"].fillna("Tidak Diketahui")
    frame["category"] = frame["category"].fillna("Tidak Diketahui")
    frame["packaging"] = frame["packaging"].fillna("Tidak Diketahui")
    frame["status"] = frame["status"].fillna("Tidak Diketahui")
    frame["membership_status"] = frame["membership_status"].fillna("Tidak Diketahui")
    frame["origin_port"] = frame["origin_port"].fillna("Tidak Diketahui")
    frame["origin_city"] = frame["origin_city"].fillna("Tidak Diketahui")
    frame["destination_port"] = frame["destination_port"].fillna("Tidak Diketahui")
    frame["destination_country"] = frame["destination_country"].fillna("Tidak Diketahui")
    frame["vessel_name"] = frame["vessel_name"].fillna("Tidak Diketahui")
    changed_text = sum(int(before[column].astype("string").ne(frame[column].astype("string")).sum()) for column in text_columns)
    _record_step(records, "Standarisasi teks dan lookup relasi", before, frame, changed_text, started, f"fuzzy threshold kategori=90; port=92; matched category={fuzzy_category_count}; matched port={fuzzy_port_count}")

    source_columns = source.columns.drop("_source_row")
    original = raw.set_index("_source_row")
    frame = frame.set_index("_source_row", drop=False)
    reasons = pd.Series(pd.NA, index=frame.index, dtype="string")
    reasons = reasons.mask(frame["shipment_id"].isna(), "shipment_id kosong")
    reasons = reasons.mask(frame["shipment_date"].isna() & reasons.isna(), "shipment_date tidak dapat diparse")
    reasons = reasons.mask(frame["qty"].isna() & reasons.isna(), "qty tidak dapat diparse")
    reasons = reasons.mask(frame["qty"].le(0) & reasons.isna(), "qty <= 0")
    reasons = reasons.mask(frame["unit_price"].isna() & reasons.isna(), "unit_price kosong/tidak dapat direkonstruksi")
    reasons = reasons.mask(frame["unit_price"].le(0) & reasons.isna(), "unit_price <= 0")
    reject_mask = reasons.notna()
    rejected_ids = frame.index[reject_mask]
    rejected_invalid = original.loc[rejected_ids, source_columns].copy()
    rejected_invalid["source_row"] = rejected_ids.to_numpy()
    rejected_invalid["reject_reason"] = reasons.loc[rejected_ids].to_numpy()
    rejected_duplicate = original.loc[duplicate_id_rows["_source_row"], source_columns].copy()
    rejected_duplicate["source_row"] = duplicate_id_rows["_source_row"].to_numpy()
    rejected_duplicate["reject_reason"] = "shipment_id berulang non-identik"
    rejected = pd.concat([rejected_duplicate, rejected_invalid], ignore_index=True)

    accepted = frame.loc[~reject_mask].copy()
    accepted["qty"] = accepted["qty"].astype("float64")
    accepted["qty_ton"] = accepted["qty_ton"].astype("float64")
    accepted["unit_price"] = accepted["unit_price"].astype("float64")
    accepted["total_nilai"] = accepted["qty_asli"] * accepted["unit_price"]
    accepted["lead_time_hari"] = (accepted["eta"] - accepted["etd"]).dt.days.astype("Int64")
    accepted["delay_hari"] = (accepted["docking_date"] - accepted["eta"]).dt.days.astype("Int64")
    accepted["is_ontime"] = accepted["delay_hari"].le(0).astype("boolean")
    accepted["day_name"] = accepted["shipment_date"].dt.dayofweek.map(DAY_NAMES_ID)
    accepted["month_name"] = accepted["shipment_date"].dt.month.map(MONTH_NAMES_ID)
    accepted["quarter"] = "Q" + accepted["shipment_date"].dt.quarter.astype("string")
    accepted["year"] = accepted["shipment_date"].dt.year.astype("Int64")
    mismatch_counts = {
        "day_name": int(normalize_text(accepted["day_name"]).ne(normalize_text(accepted["_source_day_name"])).sum()),
        "month_name": int(normalize_text(accepted["month_name"]).ne(normalize_text(accepted["_source_month_name"])).sum()),
        "quarter": int(accepted["quarter"].ne(accepted["_source_quarter"]).sum()),
        "year": int(accepted["year"].astype("string").ne(accepted["_source_year"]).sum()),
    }
    output_columns = [
        "shipment_id", "shipment_date", "customer_id", "customer_name", "customer_type",
        "product_id", "product_name", "category", "packaging", "qty_asli", "unit_asli",
        "unit", "qty_ton", "unit_price", "total_nilai", "vessel_id", "vessel_name",
        "shipping_line", "origin_port", "origin_city", "destination_port", "destination_country",
        "etd", "eta", "docking_date", "status", "membership_status", "day_name",
        "month_name", "quarter", "year", "lead_time_hari", "delay_hari", "is_ontime",
    ]
    accepted = accepted[output_columns].reset_index(drop=True)
    for column in ["customer_type", "category", "packaging", "unit", "shipping_line", "status", "membership_status", "origin_city", "destination_country"]:
        accepted[column] = accepted[column].astype("category")

    exact_removed_value = _potential_value(duplicate_rows)
    rejected_value = _potential_value(frame.loc[reject_mask]) + _potential_value(duplicate_id_rows)
    stats = {
        "steps": records,
        "raw_rows": len(source),
        "clean_rows": len(accepted),
        "rejected_rows": len(rejected),
        "identical_duplicates": int(duplicate_identical.sum()),
        "duplicate_ids_rejected": int(duplicate_id.sum()),
        "duplicate_value_impact": exact_removed_value,
        "rejected_value_impact": rejected_value,
        "reconciliation_ok": len(source) == len(accepted) + len(rejected) + int(duplicate_identical.sum()),
        "voyage": voyage_stats,
        "derived_mismatch_counts": mismatch_counts,
        "price_imputation": 0,
        "drop_pct": (len(rejected) + int(duplicate_identical.sum())) / len(source) * 100 if len(source) else 0,
    }
    return accepted, rejected.reset_index(drop=True), stats


def validate(clean: pd.DataFrame, rejected: pd.DataFrame, stats: dict[str, Any]) -> dict[str, Any]:
    checks = {
        "unique_shipment_id": bool(clean["shipment_id"].is_unique),
        "positive_qty": bool(clean["qty_asli"].gt(0).all()),
        "positive_unit_price": bool(clean["unit_price"].gt(0).all()),
        "shipment_date_complete": bool(clean["shipment_date"].notna().all()),
        "total_value_formula": bool(np.isclose(clean["total_nilai"], clean["qty_asli"] * clean["unit_price"]).all()),
        "reconciled": bool(stats["reconciliation_ok"]),
        "drop_below_warning": bool(stats["drop_pct"] <= 5),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed and failed != ["drop_below_warning"]:
        raise ValueError(f"Validasi ETL gagal: {', '.join(failed)}")
    return {
        "checks": checks,
        "clean_rows": len(clean),
        "rejected_rows": len(rejected),
        "sum_qty_ton": float(clean["qty_ton"].sum()),
        "sum_total_nilai": float(clean["total_nilai"].sum()),
        "shipment_min": clean["shipment_date"].min(),
        "shipment_max": clean["shipment_date"].max(),
    }


def load(clean: pd.DataFrame) -> int:
    columns = list(clean.columns)
    buffer = io.StringIO()
    clean.to_csv(buffer, index=False, header=False, na_rep=r"\N")
    buffer.seek(0)
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute(DDL_FILE.read_text(encoding="utf-8"))
                cursor.copy_expert(
                    f"COPY clean_data ({', '.join(columns)}) FROM STDIN WITH (FORMAT CSV, NULL '\\N')",
                    buffer,
                )
                cursor.execute("SELECT COUNT(*) FROM clean_data")
                return int(cursor.fetchone()[0])
    finally:
        conn.close()


def verify_database() -> dict[str, Any]:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT COUNT(*), COUNT(DISTINCT shipment_id), SUM(qty_ton), SUM(total_nilai),
                       MIN(shipment_date), MAX(shipment_date),
                       COUNT(*) FILTER (WHERE qty_ton <= 0 OR unit_price <= 0),
                       COUNT(*) FILTER (WHERE shipment_id IS NULL OR shipment_date IS NULL)
                FROM clean_data
            """)
            row = cursor.fetchone()
        return {
            "rows": int(row[0]), "unique_shipment_ids": int(row[1]),
            "sum_qty_ton": float(row[2] or 0), "sum_total_nilai": float(row[3] or 0),
            "shipment_min": row[4], "shipment_max": row[5],
            "invalid_measures": int(row[6]), "missing_required": int(row[7]),
        }
    finally:
        conn.close()


def write_report(stats: dict[str, Any], checks: dict[str, Any], database: dict[str, Any], elapsed: float) -> None:
    lines = [
        "MSC EXPORT/IMPORT ETL REPORT",
        f"Run: {datetime.now().isoformat(timespec='seconds')}",
        f"Source rows={stats['raw_rows']}; clean={stats['clean_rows']}; rejected={stats['rejected_rows']}; identical_duplicates_removed={stats['identical_duplicates']}",
        f"Reconciliation: raw = clean + rejected + identical_duplicates: {stats['raw_rows']} = {stats['clean_rows']} + {stats['rejected_rows']} + {stats['identical_duplicates']} -> {stats['reconciliation_ok']}",
        f"Dropped including duplicates: {stats['drop_pct']:.2f}%" + (" WARNING: exceeds 5%" if stats['drop_pct'] > 5 else ""),
        f"Missing unit_price rows dropped; price imputed={stats['price_imputation']}; currency and price basis remain unknown.",
        "",
        "TRANSFORMATION STEPS",
    ]
    for step in stats["steps"]:
        lines.append(
            f"{step['name']}: before={step['before']}; affected={step['affected']}; after={step['after']}; "
            f"value_impact={step['value_impact']:.2f}; seconds={step['seconds']:.6f}; {step['detail']}"
        )
    lines.extend([
        "",
        f"Duplicate value impact (calculable only)={stats['duplicate_value_impact']:.2f}",
        f"Rejected value impact (calculable only)={stats['rejected_value_impact']:.2f}",
        f"Date order audit: {stats['voyage']}",
        f"Derived source calendar mismatch counts: {stats['derived_mismatch_counts']}",
        "",
        "ETL VALIDATION",
        str(checks),
        "DATABASE VERIFICATION",
        str(database),
        f"Total runtime seconds={elapsed:.3f}",
    ])
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main() -> None:
    started = time.perf_counter()
    raw = extract()
    clean, rejected, stats = transform(raw)
    checks = validate(clean, rejected, stats)
    REJECTED_FILE.parent.mkdir(parents=True, exist_ok=True)
    rejected.to_csv(REJECTED_FILE, index=False)
    loaded = load(clean)
    database = verify_database()
    if loaded != len(clean) or database["rows"] != len(clean):
        raise RuntimeError(f"Loaded row count mismatch: memory={len(clean)}, COPY={loaded}, database={database['rows']}")
    if database["invalid_measures"] or database["missing_required"]:
        raise RuntimeError(f"Database validation failed: {database}")
    write_report(stats, checks, database, time.perf_counter() - started)


if __name__ == "__main__":
    main()
