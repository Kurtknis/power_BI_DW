"""Audit the MSC export/import source CSV without modifying its contents."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

INPUT = Path("data_kotor_ekspor_impor_msc.csv")
OUTPUT = Path("logs/raw_profile.txt")
MISSING_TOKENS = {"", "-", "n/a", "na", "nan", "null", "none"}
MONTHS_ID = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "desember": 12,
}
DAYS_ID = {
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4,
    "sabtu": 5,
    "minggu": 6,
}


def clean_missing(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    for column in frame.columns:
        text = frame[column].astype("string").str.strip()
        frame[column] = text.mask(text.str.casefold().isin(MISSING_TOKENS))
    return frame


def parse_date_candidates(values: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Return DMY, MDY candidates and a mask for unambiguous formats."""
    text = values.astype("string").str.strip()
    dmy = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    mdy = dmy.copy()
    patterns = [
        (r"^\d{4}-\d{2}-\d{2}(?:\s+\d{2}:\d{2}:\d{2})?$", "%Y-%m-%d"),
        (r"^\d{2}/\d{2}/\d{4}$", "%d/%m/%Y"),
        (r"^\d{2}-\d{2}-\d{4}$", "%d-%m-%Y"),
        (r"^\d{1,2}\s+[A-Za-z]+\s+\d{4}$", "%d %B %Y"),
    ]
    ambiguous = pd.Series(False, index=values.index)
    unambiguous = pd.Series(False, index=values.index)

    for pattern, fmt in patterns:
        mask = text.str.match(pattern, na=False) & dmy.isna()
        if not mask.any():
            continue
        if fmt == "%Y-%m-%d":
            parsed = pd.to_datetime(text.where(mask).str.slice(0, 10), format=fmt, errors="coerce")
            dmy = dmy.fillna(parsed)
            mdy = mdy.fillna(parsed)
            unambiguous |= mask & parsed.notna()
        elif fmt == "%d %B %Y":
            month_text = text.where(mask).str.normalize("NFKD").str.encode("ascii", errors="ignore").str.decode("ascii").str.casefold()
            for month_name, month_number in MONTHS_ID.items():
                month_text = month_text.str.replace(month_name, f"{month_number:02d}", regex=False)
            parts = month_text.str.extract(r"^(\d{1,2})\s+(\d{1,2})\s+(\d{4})$")
            parsed = pd.to_datetime(
                parts[2] + "-" + parts[1].str.zfill(2) + "-" + parts[0].str.zfill(2),
                format="%Y-%m-%d",
                errors="coerce",
            )
            dmy = dmy.fillna(parsed)
            mdy = mdy.fillna(parsed)
            unambiguous |= mask & parsed.notna()
        else:
            parsed_dmy = pd.to_datetime(text.where(mask), format=fmt, errors="coerce")
            mdy_fmt = fmt.replace("%d", "__DAY__").replace("%m", "%d").replace("__DAY__", "%m")
            parsed_mdy = pd.to_datetime(text.where(mask), format=mdy_fmt, errors="coerce")
            dmy = dmy.fillna(parsed_dmy)
            mdy = mdy.fillna(parsed_mdy)
            ambiguous |= mask & parsed_dmy.notna() & parsed_mdy.notna() & (parsed_dmy != parsed_mdy)
            unambiguous |= mask & (parsed_dmy.notna() ^ parsed_mdy.notna())
    return dmy, mdy, ambiguous & ~unambiguous


def format_counts(values: pd.Series) -> pd.Series:
    text = values.astype("string").str.strip()
    patterns = {
        "YYYY-MM-DD": r"^\d{4}-\d{2}-\d{2}$",
        "YYYY-MM-DD HH:MM:SS": r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}$",
        "DD/MM/YYYY atau MM/DD/YYYY": r"^\d{2}/\d{2}/\d{4}$",
        "DD-MM-YYYY atau MM-DD-YYYY": r"^\d{2}-\d{2}-\d{4}$",
        "D Month YYYY (Indonesia)": r"^\d{1,2}\s+[A-Za-z]+\s+\d{4}$",
        "format lain/tidak dikenal": r".+",
    }
    counts = {}
    unmatched = text.notna()
    for label, pattern in patterns.items():
        matches = text.str.match(pattern, na=False) & unmatched
        counts[label] = int(matches.sum())
        unmatched &= ~matches
    counts["kosong"] = int(text.isna().sum())
    return pd.Series(counts)


def relation_summary(frame: pd.DataFrame, key: str, attribute: str) -> list[str]:
    valid = frame[[key, attribute]].dropna()
    cardinality = valid.groupby(key)[attribute].nunique()
    stable = int((cardinality == 1).sum())
    changing = int((cardinality > 1).sum())
    lines = [
        f"{key} -> {attribute}: {stable} kunci 1:1; {changing} kunci berubah; "
        f"{frame[key].nunique(dropna=True)} kunci unik; {int(frame[attribute].isna().sum())} nilai atribut kosong."
    ]
    if changing:
        conflicts = cardinality[cardinality > 1].index
        variants = valid[valid[key].isin(conflicts)].groupby(key)[attribute].agg(lambda values: sorted(values.unique().tolist()))
        lines.append(f"  Contoh konflik: {variants.head(12).to_dict()}")
    return lines


def main() -> None:
    frame = clean_missing(pd.read_csv(INPUT, dtype="string", keep_default_na=False))
    raw_bytes = INPUT.read_bytes()
    lines: list[str] = []
    add = lines.append
    add("AUDIT DATA MENTAH MSC EKSPOR-IMPOR")
    add(f"Sumber: {INPUT}")
    add(f"Bentuk: {len(frame)} baris x {len(frame.columns)} kolom")
    add(f"Kolom: {', '.join(frame.columns)}")
    line_ending = "CRLF" if b"\r\n" in raw_bytes else "CR" if b"\r" in raw_bytes else "LF" if b"\n" in raw_bytes else "none"
    add(f"Line ending: {line_ending}")
    add("Nilai missing yang dihitung: kosong, spasi, '-', N/A/NA, nan, null, none (tanpa membedakan kapitalisasi).")

    add("\nPROFIL KOLOM")
    add("kolom | tipe sumber | unik nonmissing | missing | varian paling sering")
    for column in frame.columns:
        values = frame[column].dropna()
        top = values.value_counts().head(8).to_dict()
        numeric = pd.to_numeric(values.str.replace(",", ".", regex=False), errors="coerce")
        inferred = "numerik" if len(values) and numeric.notna().mean() > 0.9 else "teks/tanggal"
        add(f"{column} | {inferred} | {values.nunique()} | {int(frame[column].isna().sum())} | {top}")

    add("\nMISSING PER KOLOM")
    for column in frame.columns:
        missing = int(frame[column].isna().sum())
        add(f"{column}: {missing} ({missing / len(frame):.2%})")

    add("\nDUPLIKAT")
    add(f"Baris identik berlebih: {int(frame.duplicated().sum())}")
    add(f"Baris dengan shipment_id berulang setelah kemunculan pertama: {int(frame.duplicated(['shipment_id']).sum())}")
    add(f"shipment_id unik nonmissing: {frame['shipment_id'].nunique()}; kosong: {int(frame['shipment_id'].isna().sum())}")

    add("\nFORMAT TANGGAL PER KOLOM (pola teks; format numerik dengan slash/hyphen ambigu)")
    date_columns = ["shipment_date", "etd", "eta", "docking_date"]
    candidates = {}
    for column in date_columns:
        add(f"{column}: {format_counts(frame[column]).to_dict()}")
        candidates[column] = parse_date_candidates(frame[column])

    add("\nVALIDASI MEASURE DAN OUTLIER")
    numeric_columns = {}
    for column in ["qty", "unit_price"]:
        numeric_columns[column] = pd.to_numeric(frame[column], errors="coerce")
        series = numeric_columns[column].dropna()
        q1, q3 = series.quantile([0.25, 0.75])
        iqr = q3 - q1
        outliers = (series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)
        add(f"{column}: tidak dapat diparse={int(numeric_columns[column].isna().sum())}; <=0={int((numeric_columns[column] <= 0).sum())}; statistik={series.describe().round(3).to_dict()}; outlier IQR 1.5x={int(outliers.sum())}; contoh indeks={series.index[outliers][:12].tolist()}")
    add("unit: " + str(frame["unit"].value_counts(dropna=False).to_dict()))

    dmy_values = {}
    mdy_values = {}
    ambiguous_any = pd.Series(False, index=frame.index)
    for column, (dmy, mdy, ambiguous) in candidates.items():
        dmy_values[column] = dmy
        mdy_values[column] = mdy
        ambiguous_any |= ambiguous

    # Assess every DMY/MDY interpretation of the three voyage milestones.
    etd_dmy, etd_mdy, _ = candidates["etd"]
    eta_dmy, eta_mdy, _ = candidates["eta"]
    dock_dmy, dock_mdy, _ = candidates["docking_date"]
    etd_mdy = etd_mdy.mask(etd_mdy.eq(etd_dmy))
    eta_mdy = eta_mdy.mask(eta_mdy.eq(eta_dmy))
    dock_mdy = dock_mdy.mask(dock_mdy.eq(dock_dmy))
    valid_combinations = pd.Series(0, index=frame.index, dtype="int8")
    for etd_value in [etd_dmy, etd_mdy]:
        for eta_value in [eta_dmy, eta_mdy]:
            for dock_value in [dock_dmy, dock_mdy]:
                complete = etd_value.notna() & eta_value.notna() & dock_value.notna()
                ordered = complete & (etd_value <= eta_value) & (eta_value <= dock_value)
                valid_combinations += ordered.astype("int8")
    complete_dates = (
        (etd_dmy.notna() | etd_mdy.notna())
        & (eta_dmy.notna() | eta_mdy.notna())
        & (dock_dmy.notna() | dock_mdy.notna())
    )
    definitely_invalid = complete_dates & valid_combinations.eq(0)
    uniquely_resolved = complete_dates & valid_combinations.eq(1)
    ambiguous_order = complete_dates & valid_combinations.gt(1) & ambiguous_any
    add(f"qty <= 0: {int((numeric_columns['qty'] <= 0).sum())}")
    add(f"unit_price <= 0: {int((numeric_columns['unit_price'] <= 0).sum())}")
    add(f"Urutan ETD <= ETA <= docking_date pasti tidak mungkin (seluruh interpretasi tanggal): {int(definitely_invalid.sum())}")
    add(f"Urutan tanggal punya tepat satu interpretasi valid: {int(uniquely_resolved.sum())}")
    add(f"Urutan tanggal tetap ambigu (lebih dari satu interpretasi valid): {int(ambiguous_order.sum())}")
    add(f"Baris tidak lengkap/tidak valid diparse untuk tiga tanggal milestone: {int((~complete_dates).sum())}")

    month_hint = frame["month_name"].astype("string").str.strip().str.casefold().map(MONTHS_ID)
    day_hint = frame["day_name"].astype("string").str.strip().str.casefold().map(DAYS_ID)
    shipment_dmy, shipment_mdy, shipment_ambiguous = candidates["shipment_date"]
    month_matches_dmy = shipment_dmy.dt.month.eq(month_hint)
    month_matches_mdy = shipment_mdy.dt.month.eq(month_hint)
    weekday_matches_dmy = shipment_dmy.dt.dayofweek.eq(day_hint)
    weekday_matches_mdy = shipment_mdy.dt.dayofweek.eq(day_hint)
    score_dmy = month_matches_dmy.fillna(False).astype("int8") + weekday_matches_dmy.fillna(False).astype("int8")
    score_mdy = month_matches_mdy.fillna(False).astype("int8") + weekday_matches_mdy.fillna(False).astype("int8")
    hint_resolved = shipment_ambiguous & score_dmy.ne(score_mdy)
    add(f"Tanggal shipment ambigu yang dapat dipilih dari day_name/month_name sumber: {int(hint_resolved.sum())}")
    add(f"Tanggal shipment ambigu yang tidak terpecahkan oleh metadata: {int((shipment_ambiguous & ~hint_resolved).sum())}")
    add(f"month_name tidak cocok dengan kandidat tanggal DMY atau MDY: {int((shipment_dmy.notna() & shipment_mdy.notna() & ~month_matches_dmy.fillna(False) & ~month_matches_mdy.fillna(False)).sum())}")
    add(f"day_name tidak cocok dengan kandidat tanggal DMY atau MDY: {int((shipment_dmy.notna() & shipment_mdy.notna() & ~weekday_matches_dmy.fillna(False) & ~weekday_matches_mdy.fillna(False)).sum())}")

    add("\nKONSISTENSI RELASI")
    relations = [
        ("customer_id", "customer_name"),
        ("product_id", "product_name"),
        ("product_id", "category"),
        ("vessel_id", "vessel_name"),
        ("origin_port", "origin_city"),
        ("destination_port", "destination_country"),
        ("customer_id", "membership_status"),
        ("customer_id", "customer_type"),
    ]
    for key, attribute in relations:
        for line in relation_summary(frame, key, attribute):
            add(line)

    add("\nDISTRIBUSI HARGA PER UNIT")
    prices = pd.to_numeric(frame["unit_price"], errors="coerce")
    for unit, group in frame.assign(_price=prices).groupby("unit", dropna=False):
        add(f"unit={unit!r}: n={len(group)}, harga={group['_price'].describe().round(2).to_dict()}")
    add("\nDISTRIBUSI HARGA PER PRODUK (10 produk dengan sampel terbanyak)")
    price_products = frame.assign(_price=prices).groupby(["product_id", "product_name"], dropna=False)['_price'].agg(['count', 'min', 'median', 'max']).sort_values('count', ascending=False).head(10)
    add(price_products.round(2).to_string())
    add("\nHarga tidak memiliki kolom mata uang atau total nilai independen; nominal mata uang dan basis harga tidak dapat dibuktikan hanya dari kolom sumber.")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nLaporan tersimpan: {OUTPUT}")


if __name__ == "__main__":
    main()
