# Dokumentasi Arsitektur Data Warehouse MSC

Dokumentasi ini menjadi sumber kebenaran arsitektur, keputusan desain, runbook, hasil validasi, dan bukti akademik proyek SIF307. Angka hasil berasal dari log run terakhir 8 Desember 2026; identitas penulis, struktur bab, dan bobot rubrik berasal dari brief proyek.

## 1. Ringkasan Proyek

Proyek menganalisis pengiriman MSC dari pelabuhan Indonesia ke tujuan internasional pada semester I 2026. Pipeline membersihkan CSV dengan Python vectorized, memuat satu tabel staging `clean_data`, membentuk dimensi dan fakta murni dengan SQL PostgreSQL, lalu menyediakan VIEW read-only untuk dashboard Streamlit.

Pertanyaan analitik utama: volume per bulan, produk dan negara tujuan dominan, serta variasi keterlambatan menurut kapal dan rute. Nilai `total_nilai` adalah hasil `qty_asli * unit_price` dalam satuan nominal sumber. CSV tidak menyebut mata uang maupun basis harga; angka tersebut bukan klaim IDR/USD.

**Penulis:** Muhammad Raihan Akbar, NIM 2025081051, Sistem Informasi UPJ, kelas SIF-A/B. Kelas akhir masih perlu dikonfirmasi.

## 2. Arsitektur End-to-End

```mermaid
flowchart LR
    A[CSV MSC 306 x 28] --> B[Audit raw Python]
    A --> C[ETL vectorized Python]
    C --> D[01_clean_data_ddl.sql]
    C --> E[PostgreSQL clean_data via COPY]
    E --> F[02_dimensions.sql]
    F --> G[dim_*]
    E --> H[03_fact.sql]
    G --> H[fact_shipment]
    H --> I[04_constraints.sql]
    H --> J[05_validation.sql]
    H --> K[06_analysis_queries.sql]
    H --> L[07_dashboard_views.sql]
    L --> M[Streamlit + Plotly]
    C --> N[logs: ETL/reject/benchmark]
    J --> O[logs: SQL/KPI checks]
    M --> P[docs/screenshots]
    N --> Q[docs and report]
    O --> Q
    P --> Q
```

```text
CSV MSC
  |-- src/audit_msc_raw.py --------------------------> logs/raw_profile.txt
  `-- src/etl.py -> sql/01_clean_data_ddl.sql -> PostgreSQL.clean_data
                                      |                    |
                                      |                    `-> sql/02-04 -> dim_* + fact_shipment
                                      |                                         |-- sql/05 validation
                                      |                                         |-- sql/06 analysis
                                      |                                         `-- sql/07 views
                                      |                                                   |
                                      `-> logs/etl_report.txt, rejected_rows.csv            `-> dashboard Streamlit
                                                                                                  |-> KPI check
                                                                                                  `-> screenshots
All logs, SQL results, dashboard screenshots, and source decisions -> docs/ and report.
```

Python menangani raw dan `clean_data` saja. Dimensi, fakta, constraint, dan VIEW dibuat SQL. Dashboard hanya membaca SQL/VIEW.

## 3. Struktur Repo

| Path | Fungsi |
|---|---|
| `data_kotor_ekspor_impor_msc.csv` | Satu-satunya sumber raw, 306 baris dan 28 kolom |
| `.gitignore` | Mengecualikan `.env`, `.venv/`, dan cache Python dari perubahan repo |
| `.env`, `.env.example` | Konfigurasi PostgreSQL; `.env` tidak dimasukkan ke repo |
| `requirements.txt` | pandas, numpy, SQLAlchemy, psycopg2-binary, python-dotenv, rapidfuzz, Streamlit, Plotly, Playwright |
| `README.md` | Setup dan urutan run tunggal |
| `src/audit_msc_raw.py` | Profil missing, format, relasi, measure, dan harga |
| `src/etl.py` | Extract, transform, validate, COPY ke `clean_data` |
| `sql/01_clean_data_ddl.sql` | DDL eksplisit clean table |
| `sql/02_dimensions.sql` | Kalender dan dimensi bisnis |
| `sql/03_fact.sql` | Grain dan insert fakta dari clean table/dimensi |
| `sql/04_constraints.sql` | FK, CHECK, indeks |
| `sql/05_validation.sql` | Rekonsiliasi, integrity, row count dan cardinality |
| `sql/06_analysis_queries.sql` | Sepuluh query bisnis |
| `sql/07_dashboard_views.sql` | VIEW read-only dashboard |
| `dashboard/app.py` | Halaman Streamlit satu halaman |
| `dashboard/data.py` | SQL parametrik, koneksi, cache, opsi filter |
| `dashboard/theme.py` | Palet, template Plotly, CSS, formatter |
| `scripts/check_dashboard_kpis.py` | Cocokkan clean/fact/VIEW untuk lima KPI |
| `scripts/benchmark_vectorization.py` | Benchmark pada 30.600 baris |
| `scripts/capture_dashboard.py` | Playwright capture ke `docs/screenshots/` |
| `powerbi/measures.dax` | Measure cadangan SQL-to-DAX |
| `powerbi/dashboard_spec.md` | Model relasi dan rancangan Power BI cadangan |
| `docs/data_dictionary.md` | Kolom, tipe, grain, dan cardinality |
| `docs/star_schema.mmd` | Diagram relasi Mermaid |
| `docs/report_notes.md` | Bahan BAB I–VII |
| `docs/insights.md` | Insight bernomor dengan keterbatasan |
| `docs/dashboard_alt.md` | Arsitektur Streamlit dan pemetaan DAX |
| `docs/screenshot_checklist.md` | Bukti screenshot per BAB |
| `logs/raw_profile.txt` | Hasil audit raw terakhir |
| `logs/etl_report.txt`, `logs/rejected_rows.csv` | Rekonsiliasi transform dan rejected rows |
| `logs/sql_warehouse.log`, `logs/sql_analysis.log` | Validasi dan sepuluh query analitik |
| `logs/dashboard_check.txt` | Rekonsiliasi KPI langsung |
| `logs/benchmark_vectorization.txt` | Waktu vectorized vs scalar |

`src/generate_raw.py`, `src/profile_raw.py`, `src/setup_db.py`, CSV retail lama, blueprint lama, serta screenshot dashboard lama sudah dihapus. `agent.md` dipertahankan sebagai instruksi migrasi asli.

## 4. Data Lineage

| Kolom sumber | `clean_data` | Warehouse | VIEW | Konsumsi dashboard |
|---|---|---|---|---|
| `shipment_id` | ID unik | Degenerate dimension fakta | `vw_shipment_detail` | Tabel shipment |
| `shipment_date` | Date hasil resolusi | `dim_date` role shipment + FK | `vw_monthly_trend`, detail | Line bulanan, slicer bulan |
| `etd`, `eta`, `docking_date` | Date milestone; docking boleh NULL | Empat role-playing key ke `dim_date` | Detail, vessel/route performance | Delay, on-time, heatmap |
| `customer_id`, `customer_name` | Lookup/normalisasi | `dim_customer` | Detail | Tabel/filter konteks customer |
| `customer_type`, `membership_status` | Atribut per baris, bukan dimensi stabil | Tetap di fakta | Detail | Rincian shipment |
| `product_id`, `product_name`, `category` | Alias kategori; lookup hanya dengan ID valid | `dim_product` | `vw_product_summary`, detail | Treemap kategori/produk |
| `vessel_id`, `vessel_name`, `shipping_line` | Nama kanonik MSC | `dim_vessel` | `vw_vessel_performance` | Bar delay dan slicer kapal |
| `origin_port`, `origin_city` | 9 port kanonik | `dim_origin_port` | `vw_route_performance`, detail | Heatmap rute |
| `destination_port`, `destination_country` | Label standar | `dim_destination_port` | `vw_destination_summary`, route | Bar negara dan slicer tujuan |
| `status` | Himpunan status kanonik | `dim_status` | `vw_status_summary` | Donut dan slicer status |
| `packaging` | Kapitalisasi standar/Unknown | `dim_packaging` | Detail | Tabel shipment |
| `qty`, `unit`, `unit_price` | `qty_asli`, `unit_asli`, `qty_ton`, `unit_price`, `total_nilai` | Measure fakta | KPI dan ringkasan | Nilai nominal, volume ton |
| `day_name`, `month_name`, `quarter`, `year` | Dibandingkan lalu diturunkan ulang dari shipment date | Atribut `dim_date` | Tren dan detail | Label sumbu/tooltip |

## 5. Detail ETL dan Benchmark

### Transformasi

1. **Extract:** CSV dibaca sebagai string dengan `keep_default_na=False`; kolom di-trim dan token kosong dinormalisasi. Nomor baris sumber disimpan internal untuk audit reject.
2. **Duplikat:** `drop_duplicates` mengurangi 306 menjadi 300 baris, 6 identik dihapus. Setelahnya tidak ada shipment ID non-identik yang dibuang.
3. **Tanggal:** pola ISO/timestamp, slash, hyphen, dan nama bulan Indonesia diparse terpisah memakai mask dan `pd.to_datetime`. Untuk shipment date ambigu, kandidat diberi skor dari kecocokan nama bulan dan hari; run terakhir memilih 24 kandidat dan menyisakan 0 ambiguity shipment date. Tanggal milestone diuji dengan urutan ETD/ETA/docking.
4. **Measures dan satuan:** `pd.to_numeric(errors='coerce')`; 65 baris unit berubah ke bentuk kanonik. MT/ton setara ton; kg dibagi 1000. `qty_asli` dan `unit_asli` tetap disimpan.
5. **Teks dan lookup:** `.str.normalize('NFKD')`, casefold, strip, regex whitespace, `Series.map`, alias map dan lookup modus `groupby().transform()`. Customer/product ID `UNKNOWN` tidak digunakan untuk mengimputasi dimensi. Kategori menjadi 11 nilai, port asal 9 nilai. RapidFuzz `process.cdist` menjadi fallback dengan ambang kategori 90 dan port 92; run terakhir tidak memerlukan fuzzy remapping.
6. **Reject:** baris ditolak hanya untuk qty tidak valid/nonpositif (14) dan unit_price kosong/tidak dapat direkonstruksi (15). Harga tidak diimputasi karena data produk-periode tidak cukup stabil. Docking kosong tidak ditolak; delay/on-time tetap NULL. `logs/rejected_rows.csv` memuat alasan setiap baris.
7. **Derived fields:** `qty_ton`, `total_nilai`, `lead_time_hari`, `delay_hari`, `is_ontime`, serta nama hari/bulan/kuartal/tahun dihitung ulang. Isian `is_ontime` tidak dipaksakan ketika docking belum diketahui.
8. **Load:** SQL DDL eksplisit dijalankan, lalu dataframe dikirim dengan PostgreSQL `COPY FROM STDIN` dan buffer CSV, bukan insert per baris.

### Before/After Run Terakhir

| Langkah | Sebelum | Terdampak | Sesudah/clean | Dampak nilai nominal |
|---|---:|---:|---:|---:|
| Raw extract | 306 | 0 | 306 | Belum dihitung |
| Hapus duplikat identik | 306 | 6 | 300 | 304.051.670,00 terduplikasi |
| Duplikat ID non-identik | 300 | 0 | 300 | 0 |
| Parse/resolusi tanggal | 300 | 101 | 300 | 0 |
| Parse measure | 300 | 15 | 300 | 0; gagal parse ditolak pada tahap reject |
| Standarisasi satuan | 300 | 65 | 300 | 0; harga dikalikan qty asli |
| Standarisasi teks/lookup | 300 | 1.321 | 300 | 0 |
| Reject measure inti | 300 | 29 | 271 clean | -376.540.425,00 nominal terhitung pada baris yang ditolak |

Rekonsiliasi: `306 = 271 clean + 29 rejected + 6 duplikat identik`. Drop termasuk duplikat adalah 11,44%, melampaui warning 5%. Total runtime ETL terakhir 0,561 detik. Mismatch metadata sumber pada clean: 16 day name, 18 month name, 0 quarter, 0 year.

### Tanggal dan Keterbatasan Measure

Raw audit: 221 baris mempunyai tepat satu urutan valid, 37 mempunyai lebih dari satu interpretasi valid, 32 tidak mempunyai interpretasi yang memenuhi `ETD <= ETA <= docking_date`, dan 16 tidak lengkap/tidak valid diparse. Setelah 6 duplikat identik dikeluarkan, ETL melaporkan 77 urutan ambigu yang menjadi unik, 36 tetap ambigu, 32 tanpa urutan valid, dan 16 incomplete. Interpretasi terpilih menghasilkan 5 `ETA < ETD` dan 34 `docking_date < ETA`. Delay negatif dipertahankan sesuai definisi, tetapi 32 baris berurutan invalid dan keterlambatan ekstrem perlu verifikasi sumber.

Lima belas unit_price kosong tidak direkonstruksi. Harga tumpang tindih lebar per unit/produk dan tidak tersedia mata uang. Asumsi kerja: harga berlaku untuk satu unit sebagaimana tercatat; `total_nilai = qty_asli * unit_price`. Mata uang dan basis harga tidak diklaim.

### Benchmark Vectorization

Benchmark terakhir memakai 30.600 baris (CSV 306 baris direplikasi 100 kali), median tiga pengulangan:

| Operasi | Vectorized | Scalar loop | Perbandingan |
|---|---:|---:|---:|
| Parse tanggal multi-format | 0,412076 dtk | 0,529097 dtk | 1,28× lebih cepat |
| Normalisasi teks NFKD | 0,122828 dtk | 0,038604 dtk | 0,31×; `.str` lebih lambat pada uji ini |
| Imputasi nama per customer | 0,030011 dtk | 0,065995 dtk | 2,20× lebih cepat |

Loop scalar hanya pembanding benchmark; ETL utama tidak memakai `iterrows`, `itertuples`, `apply(axis=1)`, atau loop per baris.

## 6. Desain Warehouse

### Konseptual dan Logis

Grain `fact_shipment`: satu shipment per `shipment_id` yang sudah unik; pada CSV ini satu shipment membawa satu produk. `shipment_id` menjadi degenerate dimension. Entitas customer, product, vessel, origin, destination, status, dan packaging dipisahkan karena fungsi bisnisnya berbeda. `customer_type` dan `membership_status` berada di fakta karena audit membuktikan keduanya berubah per customer ID.

```mermaid
erDiagram
    dim_date ||--o{ fact_shipment : shipment_date
    dim_date ||--o{ fact_shipment : etd
    dim_date ||--o{ fact_shipment : eta
    dim_date ||--o{ fact_shipment : docking_date
    dim_customer ||--o{ fact_shipment : customer
    dim_product ||--o{ fact_shipment : product
    dim_vessel ||--o{ fact_shipment : vessel
    dim_origin_port ||--o{ fact_shipment : origin
    dim_destination_port ||--o{ fact_shipment : destination
    dim_status ||--o{ fact_shipment : status
    dim_packaging ||--o{ fact_shipment : packaging
```

Diagram dengan atribut lengkap ada di `docs/star_schema.mmd`.

### Fisik, Key, dan Ukuran

`dim_date` memiliki empat role-playing foreign key: shipment date, ETD, ETA, dan docking date. Row tanggal key 0 adalah sentinel untuk docking yang tidak diketahui; docking key fakta tetap NOT NULL dan measure delay/on-time tetap NULL. Kalender berisi seluruh tahun 2026 (365 hari) ditambah satu sentinel, total 366 row. Nama hari/bulan ditetapkan dengan CASE SQL Bahasa Indonesia.

Jumlah akhir dari `logs/sql_warehouse.log`: clean_data 271; fact_shipment 271; dim_date 366; dim_customer 16; dim_product 23; dim_vessel 13; dim_origin_port 10; dim_destination_port 13; dim_status 5; dim_packaging 6. Kardinalitas clean: 11 kategori, 11 negara tujuan, 9 origin port, 5 status, 2 unit, 12 vessel ID.

Setiap tabel memiliki PK surrogate/kalender; business key dimensi memiliki UNIQUE. Fakta memiliki 11 FK: empat ke role-playing dim_date dan tujuh ke dimensi bisnis. Constraint fakta: 11 FK, 4 CHECK (volume, harga, total formula, konversi unit), 1 PK, 1 UNIQUE shipment ID. Indeks disediakan untuk tanggal, customer, product, vessel, dan port.

Kamus kolom rinci dan tipe PostgreSQL tersedia di `docs/data_dictionary.md`.

## 7. Layer SQL

### Urutan dan Idempotency

1. `src/etl.py` membaca DDL eksplisit `sql/01_clean_data_ddl.sql`, membuat ulang clean_data, lalu COPY.
2. `sql/02_dimensions.sql` membangun kalender dan dimensi. Dijalankan ulang dengan drop/create.
3. `sql/03_fact.sql` drop/create dan memuat fakta dari clean_data melalui lookup dimensi.
4. `sql/04_constraints.sql` drop/add constraint bernama dan `CREATE INDEX IF NOT EXISTS`.
5. `sql/05_validation.sql` memeriksa integritas dan mencatat row count/cardinality/constraint.
6. `sql/06_analysis_queries.sql` menjalankan sepuluh query berkomentar tujuan bisnis.
7. `sql/07_dashboard_views.sql` membuat ulang VIEW dengan `CREATE OR REPLACE VIEW`.

### Hasil Validasi

Dari `logs/sql_warehouse.log`: clean/fact 271/271; duplicate shipment 0; orphan FK 0; FK NULL 0; invalid measures 0; total nominal clean/fact 11.869.664.776,00/11.869.664.776,00; volume clean/fact 283.394,130/283.394,130 ton; tanggal shipment min/max 2026-01-01/2026-06-28. Ketujuh pemeriksaan integritas lulus. V8–V11 mencatat tanggal kalender, ukuran tabel, cardinality label, dan jumlah constraint.

### Query Analitik

`sql/06_analysis_queries.sql` berisi 10 query: (1) volume/nilai bulanan, (2) kontribusi negara, (3) top produk menurut ton, (4) status dan delay, (5) keterlambatan rute dengan HAVING, (6) performa kapal, (7) perubahan MoM dengan CTE/LAG, (8) ranking kategori, (9) running total harian, dan (10) top produk per negara dengan RANK. Seluruh output run tersimpan di `logs/sql_analysis.log`.

VIEW antarmuka dashboard: `vw_shipment_detail`, `vw_kpi_total`, `vw_monthly_trend`, `vw_destination_summary`, `vw_product_summary`, `vw_status_summary`, `vw_vessel_performance`, `vw_route_performance`, dan `vw_insight_data`.

## 8. Layer Dashboard

`dashboard/app.py` menyusun satu halaman wide. `dashboard/data.py` menghubungkan database melalui SQLAlchemy dengan URL dari `.env`, parameter filter `ANY(:values)`, dan `st.cache_data(ttl=600)`. Semua group/aggregate terjadi di query SQL terhadap VIEW; Python hanya mengubah label/urutan dan menggambar Plotly. Dashboard tidak menulis ke PostgreSQL.

**Slicer:** bulan, negara tujuan, kategori, status, kapal. Semua memengaruhi KPI, enam visual, tabel rincian, dan insight.

**KPI:** Total Nilai Nominal (mata uang tidak diketahui), Total Volume Ton, Jumlah Shipment, On-time Rate, Average Delay. **Visual:** line bulanan; bar volume negara; treemap kategori/produk; donut status; bar delay kapal; heatmap kota asal × negara tujuan.

**Pemetaan SQL → DAX:**

| Measure SQL | Measure DAX |
|---|---|
| `SUM(total_nilai)` | `Total Nilai Nominal` |
| `SUM(qty_ton)` | `Total Volume Ton` |
| `COUNT(*)`/shipment unik | `Jumlah Shipment` |
| On-time terukur / seluruh shipment dengan docking | `On-time Rate %` |
| `AVG(delay_hari)` | `Rata-rata Delay Hari` |
| Share ton dengan ALL destination | `Kontribusi Volume %` |

Semua measure cadangan ada di `powerbi/measures.dax`; `docs/dashboard_alt.md` menjelaskan role-playing date di Power BI. Run terakhir di `logs/dashboard_check.txt` membandingkan clean_data, fact_shipment, dan vw_kpi_total: 271 shipment, 283.394,13 ton, 11.869.664.776 nominal, on-time 29,41%, rata-rata delay 8,60 hari. Seluruh 10 perbandingan lulus.

## 9. Konfigurasi, Prasyarat, Runbook

Prasyarat: Python 3.11+, PostgreSQL 16 pada instance lokal proyek, role/database yang tercantum di `.env`, Chromium/Chrome. Environment proyek: data directory `~/pgdata_dw`, port pada `.env` 5433. Credential hanya berada di `.env`, tidak di file sumber atau screenshot.

Dari root repo:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env  # hanya jika .env belum tersedia; isi sesuai instance lokal
set -a
source .env
set +a

# Start cluster yang sudah ada hanya bila statusnya stopped
/usr/lib/postgresql/16/bin/pg_ctl -D ~/pgdata_dw status
/usr/lib/postgresql/16/bin/pg_ctl -D ~/pgdata_dw -l ~/pgdata_dw/pg.log -o "-p $POSTGRES_PORT" start

.venv/bin/python src/audit_msc_raw.py
.venv/bin/python src/etl.py
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/02_dimensions.sql -f sql/03_fact.sql -f sql/04_constraints.sql
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/05_validation.sql 2>&1 | tee logs/sql_warehouse.log
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/06_analysis_queries.sql 2>&1 | tee logs/sql_analysis.log
psql -v ON_ERROR_STOP=1 -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f sql/07_dashboard_views.sql
.venv/bin/python scripts/check_dashboard_kpis.py
.venv/bin/python scripts/benchmark_vectorization.py
.venv/bin/streamlit run dashboard/app.py
```

Setelah Streamlit berjalan di `http://localhost:8501`, jalankan di terminal lain: `.venv/bin/python scripts/capture_dashboard.py`. Runbook mengasumsikan database dan role sudah ada; `setup_db.py` sengaja tidak disediakan agar tidak mengambil alih setup PostgreSQL lokal.

**Troubleshooting:**
- Connection refused: cek `pg_ctl ... status`, host dan port `.env`; start data directory yang sudah ada, jangan membuat cluster baru.
- `ModuleNotFoundError: rapidfuzz`: jalankan `.venv/bin/pip install -r requirements.txt`.
- Relation/view tidak ditemukan: jalankan ETL, SQL 02–04, SQL 05–06, lalu SQL 07 sesuai urutan.
- Dashboard kosong setelah edit/rebuild: ulangi `scripts/check_dashboard_kpis.py`, periksa view dan bersihkan cache Streamlit.
- Capture gagal meluncurkan browser: pasang Playwright Chromium atau pastikan Google Chrome/Chromium tersedia.

## 10. Asumsi, Keputusan, Keterbatasan

- MT diperlakukan setara ton; kg dibagi 1000. Qty dan unit asli tetap disimpan.
- `unit_price` dikalikan qty asli dalam unit tertulis. Tidak ada mata uang; nominal tidak diformat IDR/USD. Tidak ada imputasi harga kosong karena kestabilan produk/periode tidak terbukti.
- Ambiguitas shipment date diputuskan dengan kandidat day/month yang mendapat skor metadata tertinggi; jika skor sama, DMY menjadi fallback. Untuk milestone, urutan ETD/ETA/docking memilih interpretasi unik; unresolved dan invalid dicatat. Jumlah kandidat valid raw dan ETL berbeda karena duplikat identik sudah dihapus pada ETL.
- `delay_hari = docking_date - eta` boleh negatif; docking kosong menghasilkan NULL. Status teks tidak menggantikan perhitungan tanggal.
- Data hanya satu semester dan 271 shipment clean. Ada 5 ETA sebelum ETD, 34 docking sebelum ETA, 32 sequence milestone tanpa interpretasi valid di audit, serta tanggal sumber yang salah metadata. Analisis kinerja rute/kapal harus diperlakukan indikatif sampai sumber dikonfirmasi.
- Pentaho disebut pada brief dosen untuk extract/cleansing SQL; di proyek ini Python vectorized digunakan sesuai spesifikasi teknis. Pentaho opsional dan perlu konfirmasi dosen.
- Power BI Desktop digantikan Streamlit karena Power BI Desktop hanya tersedia untuk Windows dan repo berjalan di Linux Mint. Penerimaan Streamlit perlu konfirmasi dosen.

Usulan pengembangan: kamus produk/port otoritatif, mata uang dan price basis, timestamp sumber yang tidak ambigu, histori status, serta validasi tanggal dari manifest operasional.

## 11. Pemetaan Rubrik Dosen

| Komponen | Bobot | Bukti |
|---|---:|---|
| Pendahuluan | 5% | `docs/report_notes.md` BAB I |
| Raw Data | 10% | `logs/raw_profile.txt`, `data_kotor_ekspor_impor_msc.csv`, BAB II |
| ETL Python | 25% | `src/etl.py`, `logs/etl_report.txt`, `logs/rejected_rows.csv`, benchmark, BAB III |
| Desain Data Warehouse | 10% | SQL dim/fact, `docs/star_schema.mmd`, `docs/data_dictionary.md`, BAB IV |
| SQL | 25% | `sql/01`–`07`, `logs/sql_warehouse.log`, `logs/sql_analysis.log`, BAB V |
| Dashboard | 20% | `dashboard/`, KPI log, `docs/screenshots/`, `powerbi/` fallback, BAB VI |
| Penutup | 5% | `docs/report_notes.md` BAB VII |

Total bobot: 100%.

## 12. Pekerjaan Manual

- Konfirmasi kelas penulis, SIF-A atau SIF-B.
- Konfirmasi kepada dosen bahwa Python vectorized menggantikan Pentaho untuk extract/cleansing, dan Streamlit menggantikan Power BI Desktop.
- Konfirmasi mata uang, price basis, dan interpretasi tanggal kepada pemilik data.
- Tinjau screenshot otomatis `D1`–`D4`; ambil screenshot manual raw preview dan Mermaid bila dibutuhkan untuk laporan.
- Susun/export laporan PDF setelah review dosen.
- Unggah PDF final ke Google Drive dan atur akses `Anyone-with-link Viewer`.
