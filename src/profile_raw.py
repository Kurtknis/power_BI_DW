"""
Profiling data kotor dari data/raw/transaksi_raw.csv.
Output: logs/raw_profile.txt
"""

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

INPUT  = Path("data/raw/transaksi_raw.csv")
OUTPUT = Path("logs/raw_profile.txt")


def load_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str)
    # Normalkan missing value eksplisit supaya bisa dihitung
    df.replace(["", "-", "N/A", "nan", "NaN"], np.nan, inplace=True)
    return df


def parse_numeric(series: pd.Series) -> pd.Series:
    """Coba parse angka dari kolom yang mungkin berformat teks rupiah."""
    cleaned = (
        series.astype(str)
        .str.replace(r"Rp\s*", "", regex=True)
        .str.replace(r"\.", "", regex=True)
        .str.replace(",", ".", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def section(title: str) -> str:
    bar = "=" * 70
    return f"\n{bar}\n  {title}\n{bar}\n"


def run_profile(df: pd.DataFrame) -> str:
    lines = []
    w = lines.append

    w(section("RINGKASAN UMUM"))
    w(f"Total baris       : {len(df):,}")
    w(f"Total kolom       : {len(df.columns)}")
    w(f"Kolom             : {', '.join(df.columns)}")

    # --- Missing value ---
    w(section("MISSING VALUE (NaN / '' / '-' / 'N/A')"))
    w(f"{'Kolom':<25} {'Missing':>8} {'%':>7}")
    w("-" * 42)
    for col in df.columns:
        miss = df[col].isna().sum()
        pct  = miss / len(df) * 100
        w(f"{col:<25} {miss:>8,} {pct:>6.1f}%")

    # --- Duplikat ---
    w(section("DUPLIKAT"))
    dup_rows  = df.duplicated().sum()
    dup_tid   = df.duplicated(subset=["transaction_id"]).sum()
    w(f"Baris identik duplikat     : {dup_rows:,}")
    w(f"Transaction_id dobel       : {dup_tid:,}")

    # --- Kolom transaction_id ---
    w(section("TRANSACTION ID"))
    total_tid   = df["transaction_id"].notna().sum()
    unique_tid  = df["transaction_id"].nunique()
    w(f"Total tidak-null           : {total_tid:,}")
    w(f"Unik                       : {unique_tid:,}")
    w(f"Dobel (total - unik)       : {total_tid - unique_tid:,}")
    tid_missing = df["transaction_id"].isna().sum()
    w(f"Missing transaction_id     : {tid_missing:,}")

    # --- Tanggal ---
    w(section("KOLOM TANGGAL"))
    tgl_raw = df["tanggal"].dropna()

    def try_parse(s):
        for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%m/%d/%Y"]:
            try:
                return pd.to_datetime(s, format=fmt)
            except Exception:
                pass
        return pd.NaT

    parsed = tgl_raw.apply(try_parse)
    parsed_ok  = parsed.notna().sum()
    parsed_bad = parsed.isna().sum()
    w(f"Dapat di-parse             : {parsed_ok:,}")
    w(f"Tidak dapat di-parse       : {parsed_bad:,}")

    cutoff_future = pd.Timestamp("2025-01-01")
    cutoff_past   = pd.Timestamp("2020-01-01")
    future_dates  = (parsed > cutoff_future).sum()
    past_dates    = (parsed < cutoff_past).sum()
    w(f"Tanggal masa depan (>2024) : {future_dates:,}")
    w(f"Tanggal terlalu lama(<2020): {past_dates:,}")

    # Format detection
    fmt_counts = {}
    patterns = {
        "DD/MM/YYYY":  r"^\d{2}/\d{2}/\d{4}$",
        "YYYY-MM-DD":  r"^\d{4}-\d{2}-\d{2}$",
        "DD-Mon-YYYY": r"^\d{2}-[A-Za-z]{3}-\d{4}$",
        "MM/DD/YYYY":  r"^\d{2}/\d{2}/\d{4}$",   # ambiguous dgn DD/MM
    }
    for label, pat in [
        ("DD/MM/YYYY",  r"^\d{2}/\d{2}/\d{4}$"),
        ("YYYY-MM-DD",  r"^\d{4}-\d{2}-\d{2}$"),
        ("DD-Mon-YYYY", r"^\d{2}-[A-Za-z]{3}-\d{4}$"),
    ]:
        cnt = tgl_raw.str.match(pat).sum()
        fmt_counts[label] = cnt
        w(f"Format {label:<14}: {cnt:,}")

    # --- Numerik: harga & qty ---
    for col in ["harga_satuan", "total_harga"]:
        w(section(f"NUMERIK — {col.upper()}"))
        num = parse_numeric(df[col])
        w(f"Dapat di-parse             : {num.notna().sum():,}")
        w(f"Tidak dapat di-parse       : {num.isna().sum():,}")
        w(f"<= 0                       : {(num <= 0).sum():,}")
        w(f"Outlier > 10 juta          : {(num > 10_000_000).sum():,}")
        desc = num.dropna().describe()
        for stat in ["min", "25%", "50%", "75%", "max", "mean"]:
            w(f"  {stat:<6}: {desc[stat]:>15,.0f}")

    w(section("NUMERIK — QTY"))
    qty = pd.to_numeric(df["qty"], errors="coerce")
    w(f"Dapat di-parse             : {qty.notna().sum():,}")
    w(f"Tidak dapat di-parse       : {qty.isna().sum():,}")
    w(f"<= 0                       : {(qty <= 0).sum():,}")
    desc = qty.dropna().describe()
    for stat in ["min", "25%", "50%", "75%", "max", "mean"]:
        w(f"  {stat:<6}: {desc[stat]:>15,.2f}")

    # --- Total mismatch ---
    w(section("VALIDASI TOTAL HARGA (total != qty x harga_satuan)"))
    h = parse_numeric(df["harga_satuan"])
    q = pd.to_numeric(df["qty"], errors="coerce")
    t = parse_numeric(df["total_harga"])
    mismatch = ((h * q).round() != t.round()) & h.notna() & q.notna() & t.notna()
    w(f"Baris mismatch             : {mismatch.sum():,}")

    # --- Kategori ---
    w(section("KOLOM KATEGORI — DISTRIBUSI NILAI"))
    cat_counts = df["kategori"].value_counts(dropna=False)
    for val, cnt in cat_counts.items():
        label = str(val) if pd.notna(val) else "(missing)"
        w(f"  {label:<30} {cnt:>5,}")

    # --- Kota ---
    w(section("KOLOM KOTA — DISTRIBUSI NILAI"))
    kota_counts = df["kota"].value_counts(dropna=False)
    for val, cnt in kota_counts.items():
        label = str(val) if pd.notna(val) else "(missing)"
        w(f"  {label:<30} {cnt:>5,}")

    # --- Metode bayar ---
    w(section("KOLOM METODE BAYAR — DISTRIBUSI NILAI"))
    for val, cnt in df["metode_bayar"].value_counts(dropna=False).items():
        label = str(val) if pd.notna(val) else "(missing)"
        w(f"  {label:<25} {cnt:>5,}")

    # --- Saluran ---
    w(section("KOLOM SALURAN — DISTRIBUSI NILAI"))
    for val, cnt in df["saluran"].value_counts(dropna=False).items():
        label = str(val) if pd.notna(val) else "(missing)"
        w(f"  {label:<25} {cnt:>5,}")

    return "\n".join(lines)


def main():
    if not INPUT.exists():
        print(f"File tidak ditemukan: {INPUT}", file=sys.stderr)
        sys.exit(1)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    df = load_csv(INPUT)
    report = run_profile(df)

    OUTPUT.write_text(report)
    print(report)
    print(f"\n--- Laporan disimpan ke {OUTPUT} ---")


if __name__ == "__main__":
    main()
