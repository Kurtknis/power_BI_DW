"""
Membuat dataset transaksi penjualan kotor ~5.000 baris untuk "Toko Maju" Tangerang Selatan.
Seed tetap = 42 agar hasil reproducible.

Masalah data yang disuntikkan sesuai spec:
  - Missing value: NaN, "", "-", "N/A"
  - Duplikat: baris identik + transaction_id dobel
  - Penulisan tidak konsisten: kapital campur, spasi, typo kategori/kota
  - Format tanggal campur: DD/MM/YYYY, YYYY-MM-DD, DD-Mon-YYYY
  - Angka tersimpan sebagai teks: "Rp 15.000", pemisah ribuan
  - Data invalid: qty/harga <= 0, tanggal masa depan, total != qty x harga, outlier harga ekstrem
"""

import random
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

SEED = 42
N_CLEAN = 4_800   # baris bersih sebelum injeksi masalah
OUTPUT = Path("data/raw/transaksi_raw.csv")

random.seed(SEED)
np.random.seed(SEED)
fake = Faker("id_ID")
fake.seed_instance(SEED)

# --- Referensi domain ----------------------------------------------------------

PRODUK = [
    ("Kemeja Formal Pria",    "Atasan Pria",   149_000, 399_000),
    ("Kemeja Kasual Pria",    "Atasan Pria",    99_000, 249_000),
    ("Polo Shirt Pria",       "Atasan Pria",    79_000, 179_000),
    ("Kaos Polos Pria",       "Atasan Pria",    49_000,  99_000),
    ("Jaket Hoodie",          "Outerwear",     199_000, 499_000),
    ("Jaket Windbreaker",     "Outerwear",     249_000, 599_000),
    ("Celana Chino Pria",     "Bawahan Pria",  129_000, 299_000),
    ("Celana Jeans Slim",     "Bawahan Pria",  179_000, 399_000),
    ("Celana Jogger",         "Bawahan Pria",   99_000, 199_000),
    ("Blouse Wanita",         "Atasan Wanita",  89_000, 219_000),
    ("Dress Casual",          "Atasan Wanita", 149_000, 349_000),
    ("Rok Midi",              "Bawahan Wanita", 99_000, 249_000),
    ("Celana Kulot",          "Bawahan Wanita",119_000, 279_000),
    ("Sepatu Sneakers",       "Alas Kaki",     299_000, 799_000),
    ("Sepatu Pantofel",       "Alas Kaki",     349_000, 899_000),
    ("Sandal Kulit",          "Alas Kaki",     149_000, 349_000),
    ("Topi Baseball",         "Aksesori",       49_000, 149_000),
    ("Ikat Pinggang Kulit",   "Aksesori",       79_000, 199_000),
    ("Kacamata Hitam",        "Aksesori",       99_000, 299_000),
    ("Tas Selempang",         "Tas",           199_000, 499_000),
    ("Tas Ransel",            "Tas",           249_000, 699_000),
    ("Dompet Kulit",          "Aksesori",       79_000, 199_000),
]

KOTA = [
    "Tangerang Selatan", "Tangerang Selatan", "Tangerang Selatan",  # mayoritas
    "Jakarta Selatan", "Jakarta Barat", "Jakarta Pusat",
    "Depok", "Bekasi", "Bogor",
]

TYPO_KATEGORI = {
    "Atasan Pria":    ["Atasan pria", "atasan pria", "Atasan  Pria", "Atasaan Pria"],
    "Outerwear":      ["Outer Wear", "outerwear", "OUTERWEAR", "Outer wear"],
    "Bawahan Pria":   ["Bawahan pria", "bawahan pria", "Bawhan Pria"],
    "Atasan Wanita":  ["Atasan wanita", "atasan Wanita", "Atassan Wanita"],
    "Bawahan Wanita": ["Bawahan wanita", "bawahan wanita"],
    "Alas Kaki":      ["alas kaki", "Alas kaki", "Alaskaki"],
    "Aksesori":       ["aksesori", "Accessori", "aksesoris"],
    "Tas":            ["tas", "TAS", "Taas"],
}

TYPO_KOTA = {
    "Tangerang Selatan": ["tangerang selatan", "Tangerang  Selatan", "Tanggerang Selatan", "TangSel"],
    "Jakarta Selatan":   ["jakarta selatan", "Jaksel", "Jakarta  Selatan"],
    "Jakarta Barat":     ["jakarta barat", "Jakbar"],
    "Depok":             ["depok", "DEPOK"],
    "Bekasi":            ["bekasi", "Bkasi"],
    "Bogor":             ["bogor", "BOGOR"],
}

METODE_BAYAR = ["Transfer Bank", "Kartu Kredit", "COD", "E-Wallet", "Tunai"]
SALURAN = ["Online", "Offline", "Marketplace"]

DATE_RANGE_START = pd.Timestamp("2023-01-01")
DATE_RANGE_END   = pd.Timestamp("2024-12-31")


def rand_date(start=DATE_RANGE_START, end=DATE_RANGE_END):
    delta = (end - start).days
    return start + pd.Timedelta(days=random.randint(0, delta))


def format_date_mixed(dt):
    """Pilih format tanggal secara acak."""
    fmt = random.choices(
        ["%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%m/%d/%Y"],
        weights=[40, 35, 15, 10],
    )[0]
    return dt.strftime(fmt)


def format_price_mixed(harga: int) -> str:
    """Harga bisa jadi int bersih atau string berformat rupiah."""
    r = random.random()
    if r < 0.60:
        return str(harga)                                   # bersih
    elif r < 0.80:
        return f"Rp {harga:,.0f}".replace(",", ".")        # Rp 149.000
    elif r < 0.92:
        return f"Rp{harga:,.0f}".replace(",", ".")         # Rp149.000
    else:
        return f"{harga:,.0f}".replace(",", ".")            # 149.000


def build_clean_rows(n: int) -> list[dict]:
    rows = []
    tid = 1
    for _ in range(n):
        nama, kat, hmin, hmax = random.choice(PRODUK)
        harga = random.randrange(hmin, hmax + 1, 1_000)
        qty   = random.randint(1, 5)
        total = harga * qty
        tgl   = rand_date()
        kota  = random.choice(KOTA)
        rows.append({
            "transaction_id": f"TRX{tid:05d}",
            "tanggal":        format_date_mixed(tgl),
            "nama_produk":    nama,
            "kategori":       kat,
            "harga_satuan":   format_price_mixed(harga),
            "qty":            qty,
            "total_harga":    format_price_mixed(total),
            "nama_pelanggan": fake.name(),
            "kota":           kota,
            "metode_bayar":   random.choice(METODE_BAYAR),
            "saluran":        random.choice(SALURAN),
        })
        tid += 1
    return rows


def inject_problems(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    n = len(df)
    rng = np.random.default_rng(SEED)

    # 1. Typo kategori (5%)
    idx = rng.choice(n, size=int(n * 0.05), replace=False)
    for i in idx:
        kat = df.at[i, "kategori"]
        df.at[i, "kategori"] = random.choice(TYPO_KATEGORI.get(kat, [kat]))

    # 2. Typo kota (4%)
    idx = rng.choice(n, size=int(n * 0.04), replace=False)
    for i in idx:
        k = df.at[i, "kota"]
        df.at[i, "kota"] = random.choice(TYPO_KOTA.get(k, [k]))

    # 3. Missing value: beberapa kolom (3% per kolom)
    for col in ["nama_pelanggan", "kota", "metode_bayar", "kategori"]:
        idx = rng.choice(n, size=int(n * 0.03), replace=False)
        for i in idx:
            df.at[i, col] = random.choice([None, "", "-", "N/A"])

    # 4. Qty tidak valid: <= 0 (1%)
    idx = rng.choice(n, size=int(n * 0.01), replace=False)
    for i in idx:
        df.at[i, "qty"] = random.choice([0, -1, -3])

    # 5. Harga tidak valid: <= 0 (0.5%)
    idx = rng.choice(n, size=int(n * 0.005), replace=False)
    for i in idx:
        df.at[i, "harga_satuan"] = random.choice(["0", "-500", "-1000"])

    # 6. Total != qty x harga (2%) — intentional mismatch
    idx = rng.choice(n, size=int(n * 0.02), replace=False)
    for i in idx:
        try:
            h = int(str(df.at[i, "harga_satuan"]).replace("Rp", "").replace(".", "").replace(",", "").strip())
            q = int(df.at[i, "qty"])
            df.at[i, "total_harga"] = str(h * q + random.randint(1_000, 50_000))
        except Exception:
            pass

    # 7. Tanggal masa depan (1%)
    idx = rng.choice(n, size=int(n * 0.01), replace=False)
    for i in idx:
        future = rand_date(pd.Timestamp("2025-01-01"), pd.Timestamp("2026-06-01"))
        df.at[i, "tanggal"] = format_date_mixed(future)

    # 8. Harga outlier ekstrem (0.3%)
    idx = rng.choice(n, size=int(n * 0.003), replace=False)
    for i in idx:
        df.at[i, "harga_satuan"] = str(random.randint(50_000_000, 999_000_000))

    # 9. Duplikat baris identik: 50 baris
    dup_idx = rng.choice(n, size=50, replace=False)
    dups = df.iloc[dup_idx].copy()
    df = pd.concat([df, dups], ignore_index=True)

    # 10. Transaction ID dobel: 30 ID berbeda diapakai dua kali (baris berbeda isi)
    source_idx = rng.choice(n, size=30, replace=False)
    for i in source_idx:
        new_row = df.iloc[i].copy()
        # ubah sedikit isi supaya bukan baris identik
        new_row["qty"] = random.randint(1, 3)
        df = pd.concat([df, new_row.to_frame().T], ignore_index=True)

    return df.sample(frac=1, random_state=SEED).reset_index(drop=True)


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    print("Membuat baris bersih ...")
    rows = build_clean_rows(N_CLEAN)
    df = pd.DataFrame(rows)

    print("Menyuntikkan masalah data ...")
    df = inject_problems(df)

    df.to_csv(OUTPUT, index=False)
    print(f"Tersimpan: {OUTPUT}  ({len(df):,} baris, {len(df.columns)} kolom)")
    print("Kolom:", list(df.columns))


if __name__ == "__main__":
    main()
