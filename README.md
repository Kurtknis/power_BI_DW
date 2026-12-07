# Data Warehouse — Toko Maju (SIF307)

**Studi kasus:** Penjualan retail fashion "Toko Maju", Tangerang Selatan  
**Penulis:** [Nama] — [NIM] — [Kelas]  
**Periode data:** 2023-01-01 s.d. 2024-12-31

---

## Prasyarat

- Python 3.11+ (virtual env di `.venv/`)
- PostgreSQL 16 (instance lokal **atau** Docker)
- `pip install -r requirements.txt`
- Google Chrome atau Chromium (untuk capture screenshot otomatis, opsional)

---

## Setup Cepat

### A. Jika menggunakan PostgreSQL lokal (tanpa Docker)

```bash
# 1. Buat virtual env dan install dependensi
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Buat instance PostgreSQL milik user (port 5433) — jalankan sekali
mkdir -p ~/pgdata_dw ~/pgrun
/usr/lib/postgresql/16/bin/initdb -D ~/pgdata_dw -U dwuser --auth=trust
echo "unix_socket_directories = '$HOME/pgrun'" >> ~/pgdata_dw/postgresql.conf
/usr/lib/postgresql/16/bin/pg_ctl -D ~/pgdata_dw -l ~/pgdata_dw/pg.log -o "-p 5433" start

# Buat database
psql -h 127.0.0.1 -p 5433 -U dwuser -d postgres -c "CREATE DATABASE datawarehouse OWNER dwuser;"

# 3. Salin dan sesuaikan .env
cp .env.example .env
# Pastikan POSTGRES_PORT=5433 dan POSTGRES_PASSWORD kosong
```

### B. Jika menggunakan Docker

```bash
cp .env.example .env   # sesuaikan kredensial
docker compose up -d
# Tunggu container healthy, lalu lanjut ke langkah pipeline di bawah
# Gunakan POSTGRES_PORT=5432 di .env jika pakai Docker default
```

---

## Urutan Jalankan Pipeline

```bash
# 1. Generate raw data (~5.000 baris kotor)
.venv/bin/python src/generate_raw.py
# Output: data/raw/transaksi_raw.csv

# 2. Profiling data kotor
.venv/bin/python src/profile_raw.py
# Output: logs/raw_profile.txt

# 3. ETL → clean_data di PostgreSQL
.venv/bin/python src/etl.py
# Output: tabel clean_data, logs/etl_report.txt

# 4. Bangun warehouse (dimensi, fakta, constraint)
psql -h 127.0.0.1 -p 5433 -U dwuser -d datawarehouse \
  -f sql/02_dimensions.sql \
  -f sql/03_fact.sql \
  -f sql/04_constraints.sql

# 5. Validasi integritas warehouse
psql -h 127.0.0.1 -p 5433 -U dwuser -d datawarehouse \
  -f sql/05_validation.sql 2>&1 | tee logs/sql_warehouse.log
# Semua pelanggaran harus = 0

# 6. Query analitik
psql -h 127.0.0.1 -p 5433 -U dwuser -d datawarehouse \
  -f sql/06_analysis_queries.sql > logs/sql_analysis.log 2>&1

# 7. Jalankan dashboard web
streamlit run dashboard/app.py
# Buka browser: http://localhost:8501

# 8. Capture screenshot dashboard (opsional, butuh Chrome/Chromium)
# Di terminal lain (saat dashboard sudah berjalan):
python scripts/capture_dashboard.py
# Output: docs/screenshots/D1_*.png ... D10_*.png
```

---

## Hasil Final Check (dari DB kosong)

| Langkah | Status | Angka Kunci |
|---|---|---|
| generate_raw.py | ✓ | 4.880 baris, 11 kolom |
| profile_raw.py | ✓ | Profil tersimpan di logs/ |
| etl.py | ✓ | 4.260 baris dimuat, 620 dibuang (12,7%) |
| 02_dimensions.sql | ✓ | dim_tanggal 731, dim_produk 22, dim_pelanggan 4.125, dim_saluran 15 |
| 03_fact.sql | ✓ | fact_penjualan 4.260 baris |
| 04_constraints.sql | ✓ | 4 FK + 2 CHECK + 9 index |
| 05_validation.sql | ✓ | 9/9 validasi lulus, semua pelanggaran = 0 |
| 06_analysis_queries.sql | ✓ | 10 query, 243 baris output |

**Total revenue tersimpan:** Rp 3.366.404.000

---

## Struktur Folder

```
.
├── docker-compose.yml      # Postgres via Docker (opsional)
├── .env.example            # Template konfigurasi
├── requirements.txt        # Python dependencies
├── README.md
├── data/raw/
│   └── transaksi_raw.csv   # 4.880 baris data kotor (sintetis, seed=42)
├── src/
│   ├── generate_raw.py     # Generator dataset sintetis
│   ├── profile_raw.py      # Profiling data kotor
│   ├── etl.py              # ETL → clean_data
│   └── setup_db.py         # Helper inisialisasi DB (opsional)
├── sql/
│   ├── 01_clean_data_ddl.sql  # DDL clean_data (referensi)
│   ├── 02_dimensions.sql      # 4 tabel dimensi
│   ├── 03_fact.sql            # fact_penjualan
│   ├── 04_constraints.sql     # FK, CHECK, index
│   ├── 05_validation.sql      # 9 query validasi
│   ├── 06_analysis_queries.sql # 10 query analitik
│   └── 07_dashboard_views.sql  # 10 VIEW untuk dashboard
├── dashboard/
│   ├── app.py              # Streamlit app (layout utama)
│   ├── data.py             # Koneksi + fungsi query + cache
│   └── theme.py            # Palet warna, template Plotly, CSS
├── scripts/
│   └── capture_dashboard.py # Playwright screenshot otomatis
├── powerbi/
│   ├── measures.dax           # 10 DAX measures (untuk Windows)
│   └── dashboard_spec.md      # Spec dashboard Power BI
├── docs/
│   ├── data_dictionary.md     # Semua tabel, kolom, tipe, constraint
│   ├── star_schema.mmd        # Diagram Mermaid (ER)
│   ├── report_notes.md        # Bahan narasi BAB I–VII
│   ├── dashboard_alt.md       # Arsitektur Streamlit + pemetaan SQL→DAX
│   ├── screenshot_checklist.md # Checklist screenshot
│   └── screenshots/           # Screenshot dashboard (D1–D10, otomatis)
└── logs/
    ├── raw_profile.txt         # Profil data kotor
    ├── etl_report.txt          # Ringkasan langkah cleansing
    ├── sql_warehouse.log       # Output validasi warehouse
    ├── sql_analysis.log        # Output 10 query analitik
    └── dashboard_check.txt     # Verifikasi angka KPI dashboard
```

---

## Yang Masih Dikerjakan Manual

| Pekerjaan | File Panduan | Keterangan |
|---|---|---|
| Screenshot A1–C6 (raw data, ETL, SQL) | `docs/screenshot_checklist.md` Bagian A–C | Ambil manual dari terminal / VS Code |
| Power BI `.pbix` (jika dosen mewajibkan) | `powerbi/dashboard_spec.md` + `powerbi/measures.dax` | Hanya bisa di Windows; spec sudah lengkap |
| Tulis laporan PDF | `docs/report_notes.md` | Bahan narasi BAB I–VII sudah tersedia |
| Upload Google Drive | — | Setelah laporan selesai |

> Dashboard web (Streamlit) sudah berjalan di Linux — jalankan `streamlit run dashboard/app.py`
> dan screenshot otomatis via `python scripts/capture_dashboard.py`.
