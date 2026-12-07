"""
ETL: transaksi_raw.csv -> tabel clean_data di PostgreSQL.

Urutan langkah:
  1. Extract  — baca CSV
  2. Transform — 8 langkah cleansing berurutan
  3. Load     — buat tabel clean_data via DDL eksplisit, lalu bulk insert
  4. Report   — tulis logs/etl_report.txt

Setiap langkah mencatat jumlah baris/nilai yang terpengaruh (before vs after).
"""

import os
import re
import sys
import textwrap
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

load_dotenv(Path(__file__).parent.parent / ".env", override=True)

PG_HOST = os.getenv("POSTGRES_HOST", "localhost")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5433"))
PG_DB   = os.getenv("POSTGRES_DB",   "datawarehouse")
PG_USER = os.getenv("POSTGRES_USER", "dwuser")
PG_PASS = os.getenv("POSTGRES_PASSWORD", "")

INPUT_CSV  = Path("data/raw/transaksi_raw.csv")
LOG_FILE   = Path("logs/etl_report.txt")

# Harga satuan maksimum yang masih masuk akal untuk produk fashion Toko Maju
MAX_HARGA  = 10_000_000
# Tanggal operasional toko
MIN_DATE   = pd.Timestamp("2023-01-01")
MAX_DATE   = pd.Timestamp("2024-12-31")

# Mapping kanonik untuk kategori dan kota
KATEGORI_MAP = {
    "atasan pria":    "Atasan Pria",
    "atasan  pria":   "Atasan Pria",
    "atasaan pria":   "Atasan Pria",
    "outerwear":      "Outerwear",
    "outer wear":     "Outerwear",
    "outer wear":     "Outerwear",
    "bawahan pria":   "Bawahan Pria",
    "bawhan pria":    "Bawahan Pria",
    "atasan wanita":  "Atasan Wanita",
    "atassan wanita": "Atasan Wanita",
    "bawahan wanita": "Bawahan Wanita",
    "alas kaki":      "Alas Kaki",
    "alaskaki":       "Alas Kaki",
    "aksesori":       "Aksesori",
    "accessori":      "Aksesori",
    "aksesoris":      "Aksesori",
    "tas":            "Tas",
    "taas":           "Tas",
}

KOTA_MAP = {
    "tangerang selatan":    "Tangerang Selatan",
    "tangerang  selatan":   "Tangerang Selatan",
    "tanggerang selatan":   "Tangerang Selatan",
    "tangsel":              "Tangerang Selatan",
    "jakarta selatan":      "Jakarta Selatan",
    "jakarta  selatan":     "Jakarta Selatan",
    "jaksel":               "Jakarta Selatan",
    "jakarta barat":        "Jakarta Barat",
    "jakbar":               "Jakarta Barat",
    "jakarta pusat":        "Jakarta Pusat",
    "depok":                "Depok",
    "bekasi":               "Bekasi",
    "bkasi":                "Bekasi",
    "bogor":                "Bogor",
}

# DDL tabel clean_data — tipe data eksplisit, bukan auto-schema
CLEAN_DATA_DDL = """
DROP TABLE IF EXISTS clean_data;

CREATE TABLE clean_data (
    clean_id        SERIAL          PRIMARY KEY,
    transaction_id  VARCHAR(10)     NOT NULL,
    tanggal         DATE            NOT NULL,
    nama_produk     VARCHAR(100)    NOT NULL,
    kategori        VARCHAR(50)     NOT NULL,
    harga_satuan    INTEGER         NOT NULL,
    qty             SMALLINT        NOT NULL,
    total_harga     INTEGER         NOT NULL,
    nama_pelanggan  VARCHAR(150),
    kota            VARCHAR(60)     NOT NULL,
    metode_bayar    VARCHAR(30)     NOT NULL,
    saluran         VARCHAR(20)     NOT NULL
);
"""

# ---------------------------------------------------------------------------
# Logging helper
# ---------------------------------------------------------------------------

_log_lines: list[str] = []

def log(msg: str = "") -> None:
    print(msg)
    _log_lines.append(msg)


def log_step(title: str, before: int, after: int, detail: str = "") -> None:
    removed = before - after
    pct = removed / before * 100 if before > 0 else 0
    log(f"  [{title}]")
    log(f"    Sebelum : {before:,} baris")
    log(f"    Sesudah : {after:,} baris")
    log(f"    Dihapus : {removed:,} ({pct:.1f}%)")
    if detail:
        log(f"    Info    : {detail}")


def section(title: str) -> None:
    bar = "=" * 65
    log(f"\n{bar}\n  {title}\n{bar}")


# ---------------------------------------------------------------------------
# 1. Extract
# ---------------------------------------------------------------------------

def extract(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str)
    df.replace(["", "-", "N/A"], np.nan, inplace=True)
    return df


# ---------------------------------------------------------------------------
# 2. Transform
# ---------------------------------------------------------------------------

def parse_harga(series: pd.Series) -> pd.Series:
    """Konversi string rupiah/angka ke integer."""
    cleaned = (
        series.astype(str)
        .str.replace(r"[Rr][Pp]\s*", "", regex=True)
        .str.replace(r"\.", "", regex=True)
        .str.replace(",", ".", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def parse_tanggal(series: pd.Series) -> pd.Series:
    parsed = pd.Series(pd.NaT, index=series.index)
    for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%m/%d/%Y"]:
        mask = parsed.isna() & series.notna()
        if not mask.any():
            break
        try:
            parsed[mask] = pd.to_datetime(series[mask], format=fmt, errors="coerce")
        except Exception:
            pass
    return parsed


def transform(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    stats: dict[str, dict] = {}
    before_total = len(df)
    log(f"Baris awal   : {before_total:,}")

    # --- Langkah 1: Hapus duplikat baris identik ---
    b = len(df)
    df = df.drop_duplicates()
    stats["1_dup_baris"] = {"before": b, "after": len(df),
                             "detail": "baris identik"}
    log_step("Duplikat baris identik", b, len(df))

    # --- Langkah 2: Transaction_id dobel → simpan yang pertama muncul ---
    b = len(df)
    df = df.drop_duplicates(subset=["transaction_id"], keep="first")
    stats["2_dup_tid"] = {"before": b, "after": len(df),
                           "detail": "transaction_id dobel (keep first)"}
    log_step("Transaction_id dobel", b, len(df))

    # --- Langkah 3: Drop baris jika transaction_id null ---
    b = len(df)
    df = df.dropna(subset=["transaction_id"])
    stats["3_null_tid"] = {"before": b, "after": len(df),
                            "detail": "transaction_id NULL"}
    log_step("transaction_id NULL", b, len(df))

    # --- Langkah 4: Parse & validasi tanggal ---
    df["tanggal"] = parse_tanggal(df["tanggal"])
    b = len(df)
    # Hapus tanggal tidak terparsing
    df = df.dropna(subset=["tanggal"])
    invalid_tgl  = b - len(df)
    b2 = len(df)
    # Hapus tanggal di luar rentang operasional (masa depan / terlalu lama)
    df = df[(df["tanggal"] >= MIN_DATE) & (df["tanggal"] <= MAX_DATE)]
    out_of_range = b2 - len(df)
    stats["4_tanggal"] = {
        "before": b, "after": len(df),
        "detail": f"tidak terparsing={invalid_tgl}, di luar rentang={out_of_range}",
    }
    log_step("Validasi tanggal", b, len(df),
             f"tidak terparsing={invalid_tgl}, di luar rentang={out_of_range}")

    # --- Langkah 5: Parse & validasi harga dan qty ---
    df["harga_satuan"] = parse_harga(df["harga_satuan"])
    df["total_harga"]  = parse_harga(df["total_harga"])
    df["qty"]          = pd.to_numeric(df["qty"], errors="coerce")

    b = len(df)
    # Drop baris jika harga/qty tidak bisa diparsing
    df = df.dropna(subset=["harga_satuan", "qty", "total_harga"])
    parsed_bad = b - len(df)
    b2 = len(df)
    # Drop harga <= 0
    df = df[df["harga_satuan"] > 0]
    harga_invalid = b2 - len(df)
    b3 = len(df)
    # Drop qty <= 0
    df = df[df["qty"] > 0]
    qty_invalid = b3 - len(df)
    b4 = len(df)
    # Drop outlier harga > MAX_HARGA
    df = df[df["harga_satuan"] <= MAX_HARGA]
    outlier = b4 - len(df)

    stats["5_numerik"] = {
        "before": b, "after": len(df),
        "detail": (f"tidak terparsing={parsed_bad}, harga<=0={harga_invalid}, "
                   f"qty<=0={qty_invalid}, outlier_harga={outlier}"),
    }
    log_step("Validasi numerik", b, len(df),
             f"tidak terparsing={parsed_bad}, harga<=0={harga_invalid}, "
             f"qty<=0={qty_invalid}, outlier={outlier}")

    # Konversi ke tipe integer
    df["harga_satuan"] = df["harga_satuan"].round().astype(int)
    df["total_harga"]  = df["total_harga"].round().astype(int)
    df["qty"]          = df["qty"].astype(int)

    # --- Langkah 6: Perbaiki total_harga yang mismatch ---
    b = len(df)
    mismatch_before = (df["total_harga"] != df["harga_satuan"] * df["qty"]).sum()
    df["total_harga"] = df["harga_satuan"] * df["qty"]   # koreksi paksa
    stats["6_total_fix"] = {
        "before": mismatch_before, "after": 0,
        "detail": "total_harga di-recalculate dari harga_satuan * qty",
    }
    log(f"\n  [Perbaiki total_harga mismatch]")
    log(f"    Baris mismatch (sebelum): {mismatch_before:,}")
    log(f"    Semua baris di-recalculate  total_harga = harga_satuan x qty")

    # --- Langkah 7: Normalisasi teks (kategori, kota) ---
    before_kat  = df["kategori"].isna().sum()
    before_kota = df["kota"].isna().sum()

    df["kategori"] = (
        df["kategori"]
        .str.strip()
        .str.lower()
        .map(lambda v: KATEGORI_MAP.get(v, None) if pd.notna(v) else np.nan)
    )
    df["kota"] = (
        df["kota"]
        .str.strip()
        .str.lower()
        .map(lambda v: KOTA_MAP.get(v, None) if pd.notna(v) else np.nan)
    )

    after_kat_null  = df["kategori"].isna().sum()
    after_kota_null = df["kota"].isna().sum()
    log(f"\n  [Normalisasi teks kategori & kota]")
    log(f"    kategori null sebelum={before_kat}, setelah mapping={after_kat_null}")
    log(f"    kota null sebelum={before_kota}, setelah mapping={after_kota_null}")

    # Kategori/kota yang tidak dikenali juga di-drop
    b = len(df)
    df = df.dropna(subset=["kategori", "kota"])
    stats["7_norm_teks"] = {
        "before": b, "after": len(df),
        "detail": f"drop kategori/kota tidak dikenali setelah mapping",
    }
    log_step("Drop kategori/kota tidak dikenali", b, len(df))

    # Metode bayar — hilangkan missing
    df["metode_bayar"] = df["metode_bayar"].str.strip()
    b = len(df)
    df = df.dropna(subset=["metode_bayar"])
    stats["8_metode"] = {
        "before": b, "after": len(df),
        "detail": "drop metode_bayar NULL",
    }
    log_step("Drop metode_bayar NULL", b, len(df))

    # nama_pelanggan boleh null — isi dengan 'Tidak Diketahui'
    missing_pelanggan = df["nama_pelanggan"].isna().sum()
    df["nama_pelanggan"] = df["nama_pelanggan"].fillna("Tidak Diketahui")
    log(f"\n  [nama_pelanggan NULL]")
    log(f"    Diisi 'Tidak Diketahui': {missing_pelanggan:,} baris")

    # Pastikan saluran konsisten
    df["saluran"] = df["saluran"].str.strip().str.title()

    log(f"\nBaris akhir  : {len(df):,}")
    log(f"Total dibuang: {before_total - len(df):,} ({(before_total - len(df))/before_total*100:.1f}%)")

    return df, stats


# ---------------------------------------------------------------------------
# 3. Load
# ---------------------------------------------------------------------------

def get_conn():
    return psycopg2.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB,
        user=PG_USER, password=PG_PASS,
    )


def load(df: pd.DataFrame) -> int:
    conn = get_conn()
    cur  = conn.cursor()

    # DDL — hapus dan buat ulang tabel
    cur.execute(CLEAN_DATA_DDL)
    conn.commit()
    log(f"\n  Tabel clean_data di-drop dan dibuat ulang.")

    # Siapkan data untuk insert
    records = [
        (
            row.transaction_id,
            row.tanggal.date() if hasattr(row.tanggal, "date") else row.tanggal,
            row.nama_produk,
            row.kategori,
            int(row.harga_satuan),
            int(row.qty),
            int(row.total_harga),
            row.nama_pelanggan if pd.notna(row.nama_pelanggan) else None,
            row.kota,
            row.metode_bayar,
            row.saluran,
        )
        for row in df.itertuples(index=False)
    ]

    insert_sql = """
        INSERT INTO clean_data
            (transaction_id, tanggal, nama_produk, kategori,
             harga_satuan, qty, total_harga,
             nama_pelanggan, kota, metode_bayar, saluran)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    psycopg2.extras.execute_batch(cur, insert_sql, records, page_size=500)
    conn.commit()

    # Verifikasi row count
    cur.execute("SELECT COUNT(*) FROM clean_data;")
    count = cur.fetchone()[0]

    cur.close()
    conn.close()
    return count


# ---------------------------------------------------------------------------
# 4. Verifikasi & Report
# ---------------------------------------------------------------------------

def verify() -> dict:
    conn = get_conn()
    cur  = conn.cursor()
    results = {}

    cur.execute("SELECT COUNT(*) FROM clean_data;")
    results["total_rows"] = cur.fetchone()[0]

    cur.execute("""
        SELECT tanggal::text, COUNT(*) AS cnt
        FROM clean_data
        GROUP BY tanggal::text
        ORDER BY cnt DESC
        LIMIT 1;
    """)
    results["top_date"] = cur.fetchone()

    cur.execute("SELECT MIN(tanggal), MAX(tanggal) FROM clean_data;")
    mn, mx = cur.fetchone()
    results["date_range"] = (mn, mx)

    cur.execute("SELECT COUNT(DISTINCT transaction_id) FROM clean_data;")
    results["unique_tid"] = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*) FROM clean_data
        WHERE total_harga != harga_satuan * qty;
    """)
    results["mismatch_total"] = cur.fetchone()[0]

    cur.execute("""
        SELECT COUNT(*) FROM clean_data
        WHERE harga_satuan <= 0 OR qty <= 0;
    """)
    results["invalid_num"] = cur.fetchone()[0]

    cur.execute("""
        SELECT kategori, COUNT(*) AS cnt
        FROM clean_data
        GROUP BY kategori
        ORDER BY cnt DESC;
    """)
    results["kategori_dist"] = cur.fetchall()

    cur.close()
    conn.close()
    return results


def write_report(stats: dict, verify_results: dict) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    report_lines = [
        "=" * 65,
        "  ETL REPORT — Toko Maju Data Warehouse",
        f"  Dijalankan: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 65,
        "",
        "LANGKAH CLEANSING",
        "-" * 40,
    ]

    step_labels = {
        "1_dup_baris": "Hapus duplikat baris identik",
        "2_dup_tid":   "Hapus transaction_id dobel",
        "3_null_tid":  "Hapus transaction_id NULL",
        "4_tanggal":   "Validasi tanggal",
        "5_numerik":   "Validasi numerik (harga, qty)",
        "6_total_fix": "Perbaiki total_harga mismatch",
        "7_norm_teks": "Normalisasi kategori & kota",
        "8_metode":    "Hapus metode_bayar NULL",
    }

    for key, label in step_labels.items():
        if key not in stats:
            continue
        s = stats[key]
        b = s["before"]
        a = s["after"]
        d = s.get("detail", "")
        if key == "6_total_fix":
            report_lines.append(f"  {label}")
            report_lines.append(f"    Mismatch diperbaiki: {b:,}  →  {a:,}")
            report_lines.append(f"    {d}")
        else:
            report_lines.append(f"  {label}")
            report_lines.append(f"    Sebelum={b:,}  Sesudah={a:,}  Dihapus={b-a:,}")
            if d:
                report_lines.append(f"    {d}")

    report_lines += [
        "",
        "VERIFIKASI DI POSTGRESQL",
        "-" * 40,
        f"  Total baris clean_data     : {verify_results['total_rows']:,}",
        f"  Unique transaction_id      : {verify_results['unique_tid']:,}",
        f"  Rentang tanggal            : {verify_results['date_range'][0]} s.d. {verify_results['date_range'][1]}",
        f"  Mismatch total_harga       : {verify_results['mismatch_total']}  (harus 0)",
        f"  Harga/qty invalid          : {verify_results['invalid_num']}  (harus 0)",
        "",
        "  Distribusi kategori:",
    ]
    for kat, cnt in verify_results["kategori_dist"]:
        report_lines.append(f"    {kat:<25} {cnt:>5,}")

    LOG_FILE.write_text("\n".join(report_lines))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    section("EXTRACT")
    df_raw = extract(INPUT_CSV)
    log(f"File         : {INPUT_CSV}")
    log(f"Baris dimuat : {len(df_raw):,}  |  Kolom: {len(df_raw.columns)}")

    section("TRANSFORM")
    df_clean, stats = transform(df_raw)

    section("LOAD → clean_data")
    inserted = load(df_clean)
    log(f"  Baris ter-insert          : {inserted:,}")

    section("VERIFIKASI")
    vr = verify()
    log(f"  Row count di DB           : {vr['total_rows']:,}")
    log(f"  Unique transaction_id     : {vr['unique_tid']:,}")
    log(f"  Rentang tanggal           : {vr['date_range'][0]} — {vr['date_range'][1]}")
    log(f"  Mismatch total_harga      : {vr['mismatch_total']}  ✓" if vr['mismatch_total'] == 0
        else f"  Mismatch total_harga      : {vr['mismatch_total']}  ← masih ada!")
    log(f"  Harga/qty invalid         : {vr['invalid_num']}  ✓" if vr['invalid_num'] == 0
        else f"  Harga/qty invalid         : {vr['invalid_num']}  ← masih ada!")

    write_report(stats, vr)
    log(f"\n  Laporan tersimpan → {LOG_FILE}")


if __name__ == "__main__":
    main()
