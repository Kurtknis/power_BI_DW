# Data Warehouse Ekspor-Impor MSC

**Studi kasus:** Pengiriman ekspor-impor MSC dari pelabuhan Indonesia, semester I 2026

**Penulis:** Muhammad Raihan Akbar, 2025081051, Sistem Informasi UPJ, kelas SIF-A/B

**Mata kuliah:** SIF307 Data Warehouse, Dr. Cahyono Budy Santoso

Pipeline ini membersihkan CSV sumber dengan Python vectorized, memuat satu tabel `clean_data`, membentuk dimensi/fakta murni dengan SQL, lalu menyajikan VIEW read-only ke Streamlit. Nominal `unit_price` tidak menyertakan mata uang; `total_nilai` karena itu bersifat indikatif dan bukan klaim nilai IDR/USD.

## Prasyarat dan Konfigurasi

- Python 3.11 atau lebih baru
- PostgreSQL 16 pada instance lokal yang sudah dipakai proyek
- `.env` dengan `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, dan `POSTGRES_PASSWORD`
- Chromium/Chrome untuk capture screenshot

Buat virtual environment, pasang paket, dan salin template konfigurasi bila `.env` belum ada:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

Sesuaikan `.env` dengan instance PostgreSQL. Di lingkungan proyek ini cluster lokal berada di `~/pgdata_dw` dan port `5433`; password tidak disimpan di repo. Untuk menjalankan cluster yang sudah ada jika berhenti:

```bash
set -a
source .env
set +a
/usr/lib/postgresql/16/bin/pg_ctl -D ~/pgdata_dw -l ~/pgdata_dw/pg.log -o "-p $POSTGRES_PORT" start
```

## Urutan Eksekusi

Jalankan semua perintah dari root repo. Pastikan database dan role pada `.env` sudah tersedia.
Di terminal yang sama, ekspor konfigurasi sebelum menjalankan perintah database:

```bash
set -a
source .env
set +a

# 0. Profiling audit data sumber
.venv/bin/python src/audit_msc_raw.py

# 1. ETL membuat ulang clean_data dengan DDL eksplisit sql/01_clean_data_ddl.sql
.venv/bin/python src/etl.py

# 2. Dimensi, fakta, foreign keys, checks, dan indeks
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/02_dimensions.sql -f sql/03_fact.sql -f sql/04_constraints.sql

# 3. Validasi, analisis, lalu VIEW dashboard
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/05_validation.sql 2>&1 | tee logs/sql_warehouse.log
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/06_analysis_queries.sql 2>&1 | tee logs/sql_analysis.log
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/07_dashboard_views.sql

# 4. Audit KPI langsung terhadap clean_data dan fakta
.venv/bin/python scripts/check_dashboard_kpis.py

# 5. Benchmark vectorized vs loop/apply
.venv/bin/python scripts/benchmark_vectorization.py

# 6. Dashboard
.venv/bin/streamlit run dashboard/app.py
```

Buka `http://localhost:8501`. Setelah dashboard aktif, dari terminal lain jalankan:

```bash
.venv/bin/python scripts/capture_dashboard.py
```

Semua konfigurasi koneksi dashboard dibaca dari `.env`. Pipeline tidak membuat database baru dan tidak mengganti host/port yang telah dipilih.

## Verifikasi Run Terakhir

Dari eksekusi nyata pada database proyek:

- Raw: 306 baris, 28 kolom, CRLF; 6 duplikat identik dan 300 ID unik.
- ETL: 271 baris clean, 29 reject, 6 duplikat identik; rekonsiliasi `306 = 271 + 29 + 6` lolos. Total drop 11,44%, sehingga peringatan ambang 5% muncul.
- Clean dan fakta sama-sama 271 baris; shipment ID unik; orphan FK dan FK NULL masing-masing 0.
- `SUM(qty_ton)` sama: 283.394,130 ton. `SUM(total_nilai)` sama: 11.869.664.776 satuan nominal sumber (mata uang tidak diketahui).
- Rentang `shipment_date`: 2026-01-01 sampai 2026-06-28. Validasi ETL mengonfirmasi tidak ada measure invalid atau kolom wajib kosong di `clean_data`.

Detail run disimpan di `logs/`. Untuk hasil terperinci, termasuk penolakan dan peringatan tanggal, lihat `logs/raw_profile.txt`, `logs/etl_report.txt`, `logs/rejected_rows.csv`, dan log SQL.

## Struktur Repo

- `data_kotor_ekspor_impor_msc.csv`: satu-satunya CSV sumber.
- `src/audit_msc_raw.py`: profiling Tahap 0.
- `src/etl.py`: extract, transform, validate, COPY ke `clean_data`.
- `sql/01_clean_data_ddl.sql`–`07_dashboard_views.sql`: clean table, warehouse, validasi, analisis, dan VIEW.
- `dashboard/`: Streamlit, query parametrik, dan tema Plotly.
- `scripts/`: benchmark, audit KPI, dan screenshot Playwright.
- `docs/`: kamus data, skema, narasi, insight, dan checklist screenshot.
- `powerbi/`: spesifikasi cadangan Power BI dan pemetaan DAX.
- `logs/`: profil raw, laporan ETL, baris reject, verifikasi SQL/dashboard, benchmark.

## Pekerjaan Manual

- Pastikan kelas SIF-A atau SIF-B pada identitas laporan.
- Tinjau asumsi harga dan mata uang dengan dosen/sumber data.
- Power BI Desktop tidak tersedia di Linux Mint; Streamlit menjadi alternatif dan perlu konfirmasi dosen. Spesifikasi Power BI disimpan di `powerbi/` bila file `.pbix` diwajibkan.
- Tinjau dan masukkan screenshot yang dihasilkan ke laporan PDF, lalu unggah PDF ke Google Drive dengan akses Anyone-with-link Viewer.

Dokumentasi arsitektur menyeluruh tersedia di `documentation.md` setelah seluruh tahap dan final check selesai.
