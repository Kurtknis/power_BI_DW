# Bahan Narasi Laporan — Toko Maju Data Warehouse (SIF307)

Semua angka di dokumen ini diambil dari hasil run yang sudah diverifikasi.
Belum ada angka dari Power BI (dikerjakan manual).

---

## BAB I — Pendahuluan (bobot 5%)

### 1.1 Latar Belakang

Toko Maju adalah usaha retail fashion yang beroperasi di Tangerang Selatan dengan jangkauan pelanggan di wilayah Jabodetabek. Penjualan dilakukan melalui tiga saluran: toko fisik (Offline), toko online mandiri (Online), dan marketplace pihak ketiga (Marketplace).

Data transaksi selama dua tahun (2023–2024) tersimpan dalam format CSV yang belum terstruktur. Kolom-kolom memiliki masalah konsistensi: format tanggal tidak seragam, penulisan kategori dan kota bervariasi (kapitalisasi, typo, singkatan), nilai numerik tersimpan sebagai teks rupiah, dan terdapat baris duplikat serta data invalid.

Tanpa pengolahan yang sistematis, data tersebut tidak dapat digunakan untuk pengambilan keputusan berbasis angka. Proyek ini membangun data warehouse berskala kecil yang memungkinkan analisis tren penjualan, perbandingan kategori produk, dan evaluasi saluran distribusi.

### 1.2 Rumusan Masalah

1. Bagaimana membersihkan dan memvalidasi data transaksi yang kotor secara otomatis dan reproducible?
2. Bagaimana merancang skema star schema yang sesuai untuk data penjualan retail?
3. Produk dan kategori apa yang menghasilkan revenue tertinggi?
4. Bagaimana tren revenue Toko Maju sepanjang 2023–2024?
5. Saluran penjualan mana yang paling berkontribusi terhadap total revenue?

### 1.3 Tujuan

- Membangun pipeline ETL otomatis dari CSV kotor ke tabel bersih di PostgreSQL.
- Merancang dan mengisi star schema (1 fakta, 4 dimensi) menggunakan SQL murni.
- Menghasilkan query analitik yang menjawab pertanyaan bisnis di atas.
- Menyediakan spesifikasi dashboard Power BI yang siap diimplementasikan.

### 1.4 Batasan

- Data bersifat sintetis (di-generate dengan seed tetap = 42) untuk keperluan akademik.
- Power BI dikerjakan secara manual di luar pipeline otomatis.
- Tidak ada SCD (Slowly Changing Dimension) karena sumber tidak menyediakan riwayat perubahan atribut.

---

## BAB II — Tinjauan Pustaka (opsional, tidak termasuk rubrik utama)

Referensi singkat yang bisa disebutkan:
- Kimball, R. & Ross, M. (2013). *The Data Warehouse Toolkit*, 3rd ed. — definisi star schema, grain, dimensi, dan fakta.
- PostgreSQL 16 Documentation — window functions, CTE, generate_series.
- Microsoft Power BI Documentation — DAX time intelligence functions (TOTALYTD, DATEADD, SAMEPERIODLASTYEAR).

---

## BAB III — Desain Data Warehouse (bobot 10%)

### 3.1 Pemilihan Skema

Star schema dipilih karena:
- Query analitik sederhana dan performa tinggi (satu JOIN dari fakta ke tiap dimensi).
- Mudah dipahami oleh pengguna bisnis.
- Kompatibel langsung dengan Power BI tanpa transformasi tambahan.

Snowflake schema tidak dipilih karena tidak ada atribut dimensi yang memerlukan normalisasi lebih lanjut (misalnya, tidak ada hierarki produk yang complex).

### 3.2 Penentuan Grain

**Grain fact_penjualan**: satu baris = satu item produk dalam satu transaksi pada satu tanggal.

Implikasi grain ini:
- Jika satu struk memuat 3 produk berbeda, terdapat 3 baris di fact.
- `transaction_id` disimpan sebagai degenerate dimension (kolom di fact, bukan tabel tersendiri).
- Tidak ada agregasi pre-komputed di level fact; semua agregasi dilakukan saat query.

### 3.3 Dimensi

| Dimensi | Grain | Baris | Alasan |
|---|---|---|---|
| dim_tanggal | Satu hari | 731 | Mendukung analisis temporal: bulan, kuartal, tahun, weekend vs weekday |
| dim_produk | Produk unik | 22 | Mendukung filter dan group by kategori/produk |
| dim_pelanggan | Nama + kota | 4.125 | Mendukung analisis geografis dan segmentasi pelanggan |
| dim_saluran | Saluran + metode bayar | 15 | Mendukung analisis channel mix dan payment preference |

### 3.4 Keputusan Desain

- **dim_tanggal dibuat dari `generate_series`**, bukan dari data transaksi, agar kalender lengkap dan tidak ada gap.
- **Surrogate key pada semua dimensi** (SERIAL) agar independen dari perubahan business key.
- **dim_tanggal menggunakan integer YYYYMMDD** sebagai PK (bukan SERIAL) untuk kemudahan debugging dan join tanpa lookup tambahan.
- **Pelanggan anonim** (nama_pelanggan NULL setelah cleansing) dipetakan ke satu baris di dim_pelanggan: `("Tidak Diketahui", kota)`.

---

## BAB IV — Raw Data & ETL (bobot 10% raw data + 25% ETL = 35%)

### 4.1 Deskripsi Data Mentah

File: `data/raw/transaksi_raw.csv`  
Baris: 4.880 | Kolom: 11

Kolom: `transaction_id`, `tanggal`, `nama_produk`, `kategori`, `harga_satuan`, `qty`, `total_harga`, `nama_pelanggan`, `kota`, `metode_bayar`, `saluran`

**Masalah data yang ditemukan** (dari `logs/raw_profile.txt`):

| Masalah | Jumlah |
|---|---|
| Baris identik duplikat | 54 |
| Transaction ID dobel | 80 (net 54 dibuang setelah dedup baris) |
| Missing: kategori | 147 (3,0%) |
| Missing: nama_pelanggan | 148 (3,0%) |
| Missing: kota | 146 (3,0%) |
| Missing: metode_bayar | 145 (3,0%) |
| Tanggal masa depan (>2024) | 48 |
| Harga satuan ≤ 0 | 24 |
| Qty ≤ 0 | 49 |
| Outlier harga > Rp 10 juta | 14 |
| Total harga mismatch | 207 |
| Format tanggal campur | DD/MM/YYYY: 2.432 | YYYY-MM-DD: 1.730 | DD-Mon-YYYY: 718 |
| Harga format teks rupiah | ~40% dari kolom harga |

### 4.2 Proses ETL

Implementasi: `src/etl.py`

**Langkah-langkah cleansing** (dari `logs/etl_report.txt`):

| # | Langkah | Sebelum | Sesudah | Dihapus |
|---|---|---|---|---|
| 1 | Hapus duplikat baris identik | 4.880 | 4.826 | 54 |
| 2 | Hapus transaction_id dobel (keep first) | 4.826 | 4.800 | 26 |
| 3 | Hapus transaction_id NULL | 4.800 | 4.800 | 0 |
| 4 | Validasi tanggal (parse + rentang) | 4.800 | 4.752 | 48 |
| 5 | Validasi numerik (harga, qty, outlier) | 4.752 | 4.667 | 85 |
| 6 | Perbaiki total_harga mismatch | 108 mismatch | 0 mismatch | — |
| 7 | Normalisasi & drop kategori/kota tidak dikenali | 4.667 | 4.392 | 275 |
| 8 | Hapus metode_bayar NULL | 4.392 | 4.260 | 132 |
| — | Isi nama_pelanggan NULL → "Tidak Diketahui" | 136 diisi | — | — |

**Total dibuang**: 620 baris (12,7%)  
**Total dimuat ke clean_data**: 4.260 baris

### 4.3 Verifikasi ETL

Query verifikasi dijalankan langsung di PostgreSQL setelah load:

```
total_baris : 4.260
unique_tid  : 4.260  (tidak ada duplikat)
tanggal_min : 2023-01-01
tanggal_max : 2024-12-31
mismatch    : 0      ✓
invalid_num : 0      ✓
```

---

## BAB V — SQL Warehouse (bobot 25%)

### 5.1 DDL Dimensi dan Fakta

File-file SQL bersifat idempotent (aman dijalankan ulang):
- `sql/01_clean_data_ddl.sql` — definisi tabel clean_data
- `sql/02_dimensions.sql` — 4 dimensi dengan INSERT dari clean_data
- `sql/03_fact.sql` — fact_penjualan dengan JOIN lookup FK
- `sql/04_constraints.sql` — FK, CHECK, index
- `sql/05_validation.sql` — 9 query validasi

### 5.2 Hasil Validasi (dari `logs/sql_warehouse.log`)

| Validasi | Hasil |
|---|---|
| Row count fact = clean_data | 4.260 = 4.260 ✓ |
| Orphan FK dim_tanggal | 0 ✓ |
| Orphan FK dim_produk | 0 ✓ |
| Orphan FK dim_pelanggan | 0 ✓ |
| Orphan FK dim_saluran | 0 ✓ |
| Mismatch total_harga di fact | 0 ✓ |
| SUM total_harga fact = clean_data | Rp 3.366.404.000 = Rp 3.366.404.000 ✓ |
| Duplikat transaction_id di fact | 0 ✓ |
| tanggal_key tidak ada di dim_tanggal | 0 ✓ |

### 5.3 Query Analitik

File: `sql/06_analysis_queries.sql` | Output: `logs/sql_analysis.log`

10 query mencakup semua teknik yang diminta:

| Query | Teknik | Temuan Utama |
|---|---|---|
| Q1 | JOIN, GROUP BY, ORDER BY | Revenue tertinggi: Sep 2023 (Rp 179,6 jt) |
| Q2 | JOIN, GROUP BY, ORDER BY | Kategori #1: Alas Kaki (Rp 846,9 jt) |
| Q3 | JOIN, GROUP BY, LIMIT | Produk #1: Sepatu Pantofel (Rp 383,6 jt) |
| Q4 | JOIN, GROUP BY, HAVING | Hanya Tangerang Selatan di atas rata-rata (Rp 1,14 M) |
| Q5 | JOIN multi-dim, window % | Distribusi saluran ~33% tiap saluran per tahun |
| Q6 | CTE + LAG | MoM growth tertinggi: Juli 2024 (+27,6%) |
| Q7 | RANK PARTITION BY | Ranking produk per kategori |
| Q8 | Running total SUM OVER | Running total YTD harian |
| Q9 | CTE + RANK PARTITION | Metode terpopuler: Tunai di Marketplace, E-Wallet di Offline |
| Q10 | CTE + HAVING | 11 produk dengan qty > rata-rata kategori |

---

## BAB VI — Dashboard Visualisasi (bobot 20%)

### 6.1 Alasan Penggunaan Tool Pengganti

Power BI Desktop hanya tersedia untuk Windows. Pengembangan dilakukan di Linux Mint,
sehingga digunakan **Streamlit + Plotly** sebagai dashboard web lokal yang terhubung langsung
ke PostgreSQL warehouse yang sama.

Spesifikasi Power BI tetap tersedia di `powerbi/dashboard_spec.md` dan `powerbi/measures.dax`
untuk dikerjakan di mesin Windows jika dosen mewajibkan file `.pbix`.

> Perlu konfirmasi dosen apakah tool pengganti ini diterima. Jika wajib .pbix, kerjakan
> di Windows menggunakan `powerbi/measures.dax` (10 measure DAX sudah lengkap) dan
> `powerbi/dashboard_spec.md` (layout, relasi, langkah koneksi sudah didokumentasikan).

### 6.2 Arsitektur Koneksi

```
PostgreSQL :5433 → 10 SQL VIEW → SQLAlchemy → pandas (format only) → Plotly → Streamlit :8501
```

Semua agregasi dilakukan di SQL. Python hanya menerima hasil dan melakukan format angka
serta construct chart. Query menggunakan bind params (`ANY(:param)`) — tidak ada f-string ke SQL.

### 6.3 Pemetaan Measure SQL → DAX

| Measure | SQL | DAX |
|---|---|---|
| Total Revenue | `SUM(fp.total_harga)` via `vw_kpi_total` | `SUM(fact_penjualan[total_harga])` |
| Total Transaksi | `COUNT(*)` via `vw_kpi_total` | `COUNTROWS(fact_penjualan)` |
| AOV | `ROUND(AVG(fp.total_harga),0)` | `DIVIDE([Total Revenue],[Total Transaksi],0)` |
| Revenue MoM % | `LAG(revenue) OVER (ORDER BY tahun,bulan)` | `DATEADD(dim_tanggal[tanggal],-1,MONTH)` |
| Revenue YoY % | `(rev_2024-rev_2023)/rev_2023*100` di `vw_insight_data` | `DIVIDE([Total Revenue]-[Revenue Tahun Lalu],[Revenue Tahun Lalu])` |
| Revenue % Total | `SUM(...)*100/SUM(SUM(...)) OVER()` | `DIVIDE([Total Revenue],CALCULATE([Total Revenue],ALL(fact_penjualan)))` |

Pemetaan lengkap tersedia di `docs/dashboard_alt.md`.

### 6.4 Rancangan Visual Dashboard

Dashboard satu halaman (`dashboard/app.py`), dijalankan dengan `streamlit run dashboard/app.py`:

**Baris 1 — KPI Cards (4 card):**
- Total Revenue: Rp 3,37 M | delta MoM +19,8% (Des 2024 vs Nov 2024)
- Total Transaksi: 4.260 | delta MoM
- AOV: Rp 790.236
- Total Qty: 12.865

**Baris 2 — Tren & Komposisi:**
- Line/area chart: Revenue bulanan 2023 vs 2024 (sumbu x: bulan, dua baris per tahun)
- Bar horizontal: Revenue per kategori (Alas Kaki Rp 846,9 jt teratas)

**Baris 3 — Distribusi:**
- Donut chart: Kontribusi saluran (~33% tiap saluran)
- Bar horizontal: Revenue per kota (Tangerang Selatan dominan)
- Heatmap: Jumlah transaksi per hari × bulan (Rabu–Jumat paling aktif)

**Baris 4 — Detail:**
- Tabel top-10 produk berdasarkan revenue

**Sidebar — 4 slicer interaktif:** tahun, kategori, kota, saluran.
Semua KPI dan grafik ikut ke-filter secara real-time.

### 6.5 Insight Bisnis

Tiga insight dihitung dari `vw_insight_data` (bukan hardcode):

1. **Kategori Alas Kaki mendominasi portfolio** — Rp 846,9 jt (25,2% total); produk terlaris
   Sepatu Pantofel Rp 383,6 jt. Rekomendasi: prioritaskan stok dan promosi kategori ini.

2. **Tangerang Selatan menyumbang 33,8% revenue** — Rp 1.139.082.000 dari 7 kota.
   Rekomendasi: ekspansi program loyalitas ke Bekasi, Depok, Bogor untuk diversifikasi.

3. **Revenue 2024 turun 3,5% vs 2023** — 2023: Rp 1,713 M → 2024: Rp 1,653 M.
   Puncak penjualan konsisten di September. Rekomendasi: perkuat kampanye promosi
   menjelang September dan tinjau bulan-bulan lemah (Jun–Jul 2024).

### 6.6 Screenshot Dashboard

10 screenshot diambil otomatis via `scripts/capture_dashboard.py` (Playwright + Chrome headless),
tersimpan di `docs/screenshots/D1_*.png` s.d. `D10_*.png`. Detail di `docs/screenshot_checklist.md` Bagian D.

Verifikasi angka KPI tersimpan di `logs/dashboard_check.txt`:
- Total Revenue dashboard = Rp 3.366.404.000 = `SUM(total_harga)` dari `fact_penjualan` ✓
- Tidak ada "No data" atau error di seluruh screenshot ✓

---

## BAB VII — Penutup (bobot 5%)

### 7.1 Kesimpulan

1. Pipeline ETL berhasil membersihkan 12,7% data kotor (620 dari 4.880 baris) secara otomatis dengan 8 langkah yang terdokumentasi dan reproducible.

2. Star schema dengan 1 fakta dan 4 dimensi berhasil dibangun menggunakan SQL murni. Semua 9 validasi integritas lulus: orphan FK = 0, SUM measure cocok, duplikat = 0.

3. Kategori **Alas Kaki** menghasilkan revenue tertinggi (Rp 846,9 juta, 25,2% dari total), diikuti **Tas** dan **Outerwear**. Produk terlaris adalah **Sepatu Pantofel** (Rp 383,6 juta).

4. Total revenue 2024 (Rp 1,653 miliar) sedikit lebih rendah dari 2023 (Rp 1,713 miliar), dengan penurunan ~3,5%. Bulan September konsisten menjadi puncak penjualan di kedua tahun.

5. Distribusi saluran (Online/Offline/Marketplace) hampir merata di angka ~33% tiap saluran per tahun, menunjukkan tidak ada dominasi satu saluran.

### 7.2 Saran

- Tambahkan dimensi wilayah yang lebih granular (kecamatan) untuk analisis geo yang lebih dalam.
- Implementasikan SCD Type 2 pada dim_pelanggan jika atribut pelanggan (seperti kota) berubah seiring waktu.
- Jadwalkan ETL secara periodik (cron/Airflow) untuk memperbarui warehouse saat data baru masuk.
- Tambahkan monitoring pipeline dengan alerting jika row count atau SUM measure menyimpang dari threshold.
