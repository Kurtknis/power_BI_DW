ROLE
Lu senior data engineer yang lagi ngebangun repo proyek UAS Data Warehouse (SIF307) gw dari nol sampai bisa jalan. Kerjain langsung di repo ini: bikin file, jalanin, perbaiki kalau error, jangan cuma jelasin.

INPUT
- Studi kasus: [contoh: penjualan retail "Toko X" di Tangerang Selatan / F&B / e-commerce]
- Raw data: [ada di data/raw/nama_file.csv] ATAU [belum ada, generate dataset kotor sintetis ~5.000 baris]
- Penulis: [nama, NIM, kelas]

STACK
Python 3.11+ (pandas, SQLAlchemy, psycopg2-binary, python-dotenv, Faker kalau perlu), PostgreSQL 16 via Docker Compose, Power BI Desktop (dikerjain manual sama gw), semua config lewat .env.

ALUR PROYEK
raw CSV kotor -> ETL Python -> 1 tabel clean_data di PostgreSQL -> SQL murni bikin dim_* dan fact_* -> Power BI baca tabel DW -> laporan PDF.

STRUKTUR REPO
.
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── README.md                 (cara setup + urutan run, singkat)
├── data/raw/                 (CSV kotor)
├── src/
│   ├── generate_raw.py       (hanya kalau dataset disintesis, seed tetap)
│   ├── profile_raw.py        (profiling data kotor)
│   └── etl.py                (extract/transform/validate/load)
├── sql/
│   ├── 01_clean_data_ddl.sql
│   ├── 02_dimensions.sql
│   ├── 03_fact.sql
│   ├── 04_constraints.sql
│   ├── 05_validation.sql
│   └── 06_analysis_queries.sql
├── powerbi/
│   ├── measures.dax
│   └── dashboard_spec.md
├── docs/
│   ├── data_dictionary.md
│   ├── star_schema.mmd       (Mermaid) 
│   ├── report_notes.md       (bahan narasi per BAB I-VII)
│   └── screenshot_checklist.md
└── logs/                     (output run disimpan di sini sebagai bukti)

ATURAN KERAS
1. Dimensi dan fakta HARUS dibentuk dan diisi pakai SQL PostgreSQL. Python cuma sampai clean_data. Power BI cuma baca.
2. Minimal 1 fact dan 3 dimensi (pakai dim_tanggal lengkap + surrogate key). Grain fakta ditulis eksplisit di komentar SQL dan di docs.
3. Semua nama tabel/kolom konsisten di semua file. Jangan rename di tengah jalan.
4. SQL idempotent: aman dijalankan ulang (DROP ... IF EXISTS / TRUNCATE yang jelas urutannya).
5. clean_data dibuat dengan DDL eksplisit (tipe data bener), bukan to_sql auto-schema.
6. Setiap langkah cleansing di etl.py nyatet jumlah baris/nilai yang kena ke logs/etl_report.txt (sebelum vs sesudah: baris, missing, duplikat, nilai invalid).
7. Jangan ngarang angka. Semua angka di docs diambil dari hasil run beneran. Kalau belum dijalankan, bilang belum.
8. Kode bersih dan nggak keliatan di-generate massal: nama jelas, fungsi kecil, komentar cuma buat alasan keputusan (bukan narasi tiap baris), nggak ada emoji, nggak ada over-engineering. Tulisan di docs pakai Bahasa Indonesia baku yang natural, hindari kalimat klise.
9. Kalau ada keputusan desain yang ambigu, pilih yang paling masuk akal, catat di docs/report_notes.md, jangan berhenti nanya kecuali bener-bener buntu.

MASALAH DATA YANG HARUS ADA DI RAW (kalau disintesis) / DICARI (kalau gw punya data)
missing value (NaN, "", "-", "N/A"), duplikat (baris identik + ID transaksi dobel), penulisan tidak konsisten (kapital, spasi, typo kategori/kota/produk), format tanggal campur, angka tersimpan sebagai teks ("Rp 15.000", pemisah ribuan), data invalid (qty/harga <= 0, tanggal masa depan, total != qty x harga, outlier ekstrem). Kalau pakai data gw, laporkan yang beneran ada, jangan nambah masalah fiktif.

URUTAN KERJA (kerjain berurutan, commit kecil per tahap, jalanin dan verifikasi tiap tahap sebelum lanjut)
1. Scaffold repo + docker-compose Postgres + .env.example + requirements. Pastikan DB bisa connect.
2. Raw data: generate_raw.py (atau pakai data gw) + profile_raw.py -> logs/raw_profile.txt.
3. etl.py end-to-end sampai clean_data terisi. Simpan logs/etl_report.txt dan hasil query pembuktian di PostgreSQL.
4. SQL warehouse 01-05: dimensi, fakta, PK/FK, validasi (row count clean_data vs fact, orphan FK = 0, SUM measure cocok). Jalankan lewat psql, simpan output ke logs/.
5. 06_analysis_queries.sql: minimal 8 query (JOIN, GROUP BY, HAVING, CTE, window function ranking dan running total). Jalankan, simpan hasil ke logs/.
6. powerbi/measures.dax: minimal 5 measure (Total Revenue, Total Transaksi, AOV, Revenue MoM %, Top-N atau YTD) dengan penjelasan satu baris tiap measure. dashboard_spec.md: 3 KPI card, minimal 5 visual (jenis, sumbu, alasan), 2+ slicer, layout satu halaman, relasi model (1:*, arah filter), langkah koneksi ke PostgreSQL (localhost:5432).
7. docs: data_dictionary.md, star_schema.mmd, report_notes.md (bahan isi BAB I-VII sesuai bobot rubrik: ETL 25%, SQL 25%, Power BI 20%, raw data 10%, desain DW 10%, pendahuluan 5%, penutup 5%), screenshot_checklist.md (nomor, apa yang di-capture, perintah/layar asalnya, BAB tujuan).
8. Final check: jalankan ulang dari DB kosong pakai README (docker compose up -> etl -> sql 01-06) dan pastikan semuanya lolos. Kasih ringkasan: apa yang jalan, apa yang masih harus gw kerjain manual (Power BI + screenshot + PDF + upload Google Drive).

OUTPUT TIAP TAHAP
Singkat aja: file apa yang dibuat/diubah, hasil verifikasi (angka dari run), dan masalah kalau ada. Jangan ulang isi kode di chat.

Mulai dari tahap 1.