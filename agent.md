ROLE
Lu senior data engineer. Repo ini sebelumnya dibangun di atas dataset sintetis (Toko Maju). Sekarang gw ganti total ke CSV asli: data/raw/data_kotor_ekspor_impor_msc.csv. Refactor repo yang ada, jangan bikin repo baru. Kerjain langsung: bikin file, jalanin, perbaiki kalau error. Jangan cuma jelasin.

INPUT
- Studi kasus: pengiriman ekspor-impor kontainer/curah MSC (Mediterranean Shipping Company) dari pelabuhan Indonesia ke luar negeri, semester 1 2026.
- Penulis: Muhammad Raihan Akbar, NIM 2025081051, Sistem Informasi UPJ, kelas [SIF-A/B]
- Mata kuliah: SIF307 Data Warehouse, dosen Dr. Cahyono Budy Santoso.

STACK (tetap)
Python 3.11+, pandas, numpy, SQLAlchemy, psycopg2-binary, python-dotenv, rapidfuzz (hanya untuk fuzzy matching vectorized), PostgreSQL 16, Streamlit + Plotly sebagai pengganti Power BI (gw di Linux Mint). Pakai setup Postgres yang sekarang udah jalan di mesin ini (deteksi host/port dari .env), jangan ganti jalur. Semua config lewat .env.

ALUR
raw CSV -> ETL Python (vectorized) -> 1 tabel clean_data -> SQL murni bikin dim_*/fact_* -> VIEW -> dashboard Streamlit -> docs. Power BI Desktop nggak tersedia; folder powerbi/ (measures.dax + dashboard_spec.md) tetap dijaga sebagai spesifikasi cadangan kalau dosen mewajibkan .pbix.

FAKTA CSV (hasil inspeksi gw; tetap verifikasi ulang lewat profiling, jangan percaya buta)
- 306 baris, 28 kolom: shipment_id, shipment_date, day_name, month_name, quarter, year, customer_id, customer_name, customer_type, product_id, product_name, category, packaging, qty, unit, unit_price, vessel_id, vessel_name, shipping_line, origin_port, origin_city, destination_port, destination_country, etd, eta, docking_date, status, membership_status.
- shipment_id hanya 300 unik, ada 6 baris duplikat identik. Line ending CRLF.
- Kosong: customer_name 22, product_id dan product_name 10, packaging 24, unit_price 15, docking_date 16, status 23, membership_status 36, category 3.
- Penulisan tidak konsisten: category 50 varian untuk sekitar 8 kategori, customer_type 7 varian (Importer/buyer/Eksportir dengan kapitalisasi beda), unit 8 varian (ton/TON/MT/Kg/KG/kg), shipping_line 6 varian untuk satu entitas MSC, origin_port 28 varian untuk sekitar 9 kota, month_name 17 varian, day_name 14 varian, nama customer huruf kecil semua.
- Tanggal (shipment_date, etd, eta, docking_date) campur format: YYYY-MM-DD, YYYY-MM-DD HH:MM:SS, DD/MM/YYYY, MM/DD/YYYY, DD-MM-YYYY, MM-DD-YYYY, "07 April 2026", "10 Februari 2026" (bulan Indonesia).
- Ada qty = 0. Satuan campur ton/MT/Kg. Ada kemungkinan baris yang ETA lebih awal dari ETD atau docking sebelum ETA (cek dulu, laporkan yang benar-benar ada).

TAHAP 0 - AUDIT (belum nulis ETL)
1. Profil lengkap: tipe, kosong (semua bentuk: "", "-", "N/A", spasi), unik, varian nilai, rentang, duplikat identik dan duplikat shipment_id, format tanggal per kolom (hitung per pola regex), invalid (qty <= 0, harga <= 0, urutan tanggal tidak logis, outlier). Simpan ke logs/raw_profile.txt. Hanya masalah yang beneran ada.
2. Cek konsistensi relasi: customer_id -> customer_name, product_id -> product_name -> category, vessel_id -> vessel_name, origin_port -> origin_city, destination_port -> destination_country, customer_id -> membership_status dan customer_type. Mana yang 1:1 (bisa dipakai lookup untuk imputasi) dan mana yang berubah per baris (berarti bukan atribut dimensi stabil).
3. Cek harga: distribusi unit_price per unit dan per produk. Tentuin apakah harga per satuan yang tertulis atau per ton. Mata uang tidak tertulis di CSV: jangan ngarang USD atau IDR, catat sebagai asumsi eksplisit di docs.
4. Tulis ringkasan audit dan usulan skema di docs/report_notes.md. Lanjut sendiri kecuali ada yang bener-bener buntu.

TAHAP 1 - BERSIHIN JEJAK LAMA
Hapus generate_raw.py, setup_db.py kalau tak terpakai, dan semua referensi "Toko Maju", "sintetis", "seed", fashion, retail, kolom lama, angka lama (4.880, 4.260, Rp 3.366.404.000, dst.) di semua file, view, dashboard, docs, README. README satu jalur setup, urutan run mencakup 01_clean_data_ddl.sql.

TAHAP 2 - ETL VECTORIZED (src/etl.py)
Fungsi terpisah: extract / transform / validate / load. ATURAN VEKTORISASI (keras):
- Dilarang: iterrows, itertuples, apply(axis=1), loop for per baris, applymap per sel, list comprehension per baris untuk transformasi data. Kalau ada yang tampak butuh apply, cari padanan vectorized dulu dan catat alasan kalau terpaksa.
- Wajib pakai: akses .str.* (strip, lower, normalize NFKD, replace regex, casefold), Series.map dengan dict/lookup, np.select dan np.where untuk aturan bersyarat, boolean mask, pd.to_datetime(format=..., errors="coerce") per kelompok pola yang dipilih lewat mask regex, groupby().transform() untuk imputasi modus/ffill per kunci, merge dengan tabel lookup untuk standardisasi dan imputasi, pd.to_numeric(errors="coerce"), astype("category") untuk kolom berulang, drop_duplicates dan duplicated vectorized.
- Fuzzy matching sisa typo: rapidfuzz.process.cdist terhadap daftar nilai kanonik (matrix vectorized), threshold dicatat.
- Load: DDL eksplisit dari sql/01_clean_data_ddl.sql lalu bulk insert via COPY FROM STDIN (psycopg2 copy_expert + buffer CSV in-memory). Bukan execute_batch atau insert per baris.
Aturan transformasi:
- Tanggal: parse per pola. Untuk tanggal ambigu DD/MM vs MM/DD (kedua bagian <= 12), tentuin pakai kolom day_name dan month_name yang ada di baris yang sama (vectorized: bandingkan hasil kandidat DD/MM dan MM/DD terhadap nama bulan dan nama hari), lalu fallback ke urutan logis etd <= eta <= docking_date. Catat berapa baris yang diselesaikan lewat tiap aturan dan berapa yang tetap ambigu.
- Satuan: standarisasi ke ton (MT = ton, Kg dibagi 1000), simpan juga unit asli dan qty asli untuk jejak audit. Aturan harga sesuai hasil audit tahap 0, ditulis jelas.
- Kolom day_name, month_name, quarter, year diturunkan ulang dari tanggal bersih (bukan dipercaya dari sumber), lalu bandingkan dengan nilai sumber dan laporkan ketidakcocokan.
- Standardisasi teks: customer_name (title case aturan PT/CV), customer_type, category, shipping_line jadi satu nilai kanonik, origin_port ke nama kanonik, status ke himpunan tetap (Delivered, In Transit, Delayed, dst. sesuai varian yang ada, termasuk "Terlambat").
- Prioritas penanganan: koreksi/standardisasi > imputasi berbasis lookup relasi 1:1 (misal customer_name dari customer_id, product_name dan category dari product_id) > "Tidak Diketahui" untuk atribut deskriptif > drop. Drop hanya untuk: duplikat, shipment_id kosong, tanggal inti atau measure (qty, unit_price) yang tidak bisa direkonstruksi secara jujur.
- unit_price kosong: coba rekonstruksi dari harga produk yang sama pada periode berdekatan hanya kalau polanya stabil dan dapat dipertanggungjawabkan; kalau tidak, drop dan catat dampak nilainya.
- Kolom turunan di clean_data: qty_ton, total_nilai (qty * harga sesuai aturan), lead_time_hari (eta - etd), delay_hari (docking_date - eta, boleh negatif), is_ontime.
- Setiap langkah mencatat: baris awal, baris terdampak, baris akhir, dan dampak ke total nilai. Tulis ke logs/etl_report.txt; baris yang di-drop disimpan ke logs/rejected_rows.csv dengan reject_reason. Peringatan kalau drop > 5%. Catat waktu eksekusi per langkah.
- Rekonsiliasi: baris raw = clean + rejected + duplikat dibuang.
- scripts/benchmark_vectorization.py: bandingkan waktu versi vectorized vs versi loop/apply pada beberapa transformasi inti (parse tanggal, standardisasi teks, imputasi) dengan data diperbesar (replikasi CSV sampai puluhan ribu baris). Simpan logs/benchmark_vectorization.txt. Ini bukti vektorisasi untuk laporan BAB III.

TAHAP 3 - WAREHOUSE SQL (sql/02-05)
Rancang dari kolom nyata. Saran awal (boleh disesuaikan setelah audit, alasan dicatat):
- Grain fakta: satu baris pengiriman (shipment) per produk.
- dim_tanggal sebagai role-playing: shipment_date_key, etd_key, eta_key, docking_date_key semua FK ke satu dim_tanggal. Rentang dari MIN/MAX tanggal di clean_data (dibulatkan ke awal/akhir tahun), nama bulan dan hari Indonesia lewat CASE/lookup eksplisit, bukan locale PostgreSQL.
- dim_customer (customer_id stabil, tipe, membership kalau konsisten per customer), dim_produk (produk + kategori), dim_kapal (kapal + shipping line), dim_pelabuhan_asal dan dim_pelabuhan_tujuan (role-playing atau satu dim_pelabuhan dengan peran), dim_status (status pengiriman), dim_kemasan atau junk dimension kalau lebih masuk akal.
- Measure: qty_ton, unit_price, total_nilai, lead_time_hari, delay_hari. Business key shipment_id sebagai degenerate dimension.
- Jangan gabung atribut independen ke satu dimensi tanpa alasan bisnis tertulis.
- Surrogate key, PK, FK, CHECK, index. Semua idempotent. Dimensi dan fakta dibentuk dan diisi murni dengan SQL.
- 05_validation.sql: row count clean_data = fact, orphan FK = 0, SUM(total_nilai) dan SUM(qty_ton) cocok, shipment_id unik di fakta, tidak ada NULL di FK. Harus lolos dari DB kosong.
- 06_analysis_queries.sql: minimal 10 query bermakna (JOIN, GROUP BY, HAVING, CTE, RANK, running total, LAG MoM, Top-N, kontribusi persen, analisis keterlambatan per kapal/rute/negara). Komentar tujuan bisnis satu baris per query. Jalankan semua, simpan ke logs/sql_analysis.log.
- 07_dashboard_views.sql: VIEW read-only (CREATE OR REPLACE) sebagai antarmuka dashboard.

TAHAP 4 - DASHBOARD STREAMLIT (dashboard/, tetap)
Satu halaman, layout wide. Minimal 3 KPI card (Total Nilai, Total Volume ton, Jumlah Shipment, plus On-time Rate atau Avg Delay), minimal 5 grafik berjenis beda (tren bulanan, bar negara tujuan, top produk/kategori, donut status, heatmap atau bar keterlambatan per kapal/rute), minimal 2 slicer di sidebar (bulan/kuartal, negara tujuan, kategori, status, kapal) yang memfilter semua visual. Semua agregasi di SQL, query parametrik, st.cache_data. Panel Insight Bisnis (minimal 3, angka dari query), expander Model Data (star schema + tabel relasi) dan Koneksi. Palet terbatas, format angka konsisten, judul grafik berupa insight, nggak bergaya template AI. Minimal 3 measure SQL dipetakan ke DAX di powerbi/measures.dax (tabel pemetaan di docs/dashboard_alt.md). scripts/capture_dashboard.py menghasilkan screenshot ke docs/screenshots/. Cocokkan KPI tanpa filter dengan SUM/COUNT langsung dari fakta dan clean_data, simpan ke logs/dashboard_check.txt.

TAHAP 5 - DOKUMEN
docs/data_dictionary.md, star_schema.mmd, report_notes.md (BAB I-VII sesuai sistematika dosen: II Raw Data, III ETL Python, IV Desain DW, V SQL, VI Dashboard dan Analisis, VII Penutup; porsi sesuai rubrik ETL 25%, SQL 25%, Dashboard 20%, Raw 10%, Desain 10%, Pendahuluan 5%, Penutup 5%), insights.md (minimal 5 insight dengan angka dari log + keterbatasan), screenshot_checklist.md (nomor BAB benar). Catat di report_notes.md: brief dosen nyebut Pentaho untuk extract + cleansing SQL, tandai opsional dan perlu konfirmasi dosen; dan Power BI diganti Streamlit karena Power BI Desktop hanya Windows, perlu konfirmasi dosen.

TAHAP 6 - FINAL CHECK
Dari DB kosong: setup -> etl.py -> sql 01-07 -> dashboard jalan -> capture. Semua lolos tanpa edit manual. Pastikan nggak ada sisa angka atau nama dari dataset lama.

TAHAP 7 (TERAKHIR) - documentation.md
Setelah semua tahap lolos, tulis documentation.md di root repo: dokumentasi arsitektur lengkap sebagai satu sumber kebenaran. Isi wajib:
1. Ringkasan proyek dan tujuan bisnis.
2. Diagram arsitektur end-to-end (Mermaid + ASCII): sumber -> ETL -> clean_data -> warehouse -> VIEW -> dashboard -> docs/logs.
3. Struktur repo beserta fungsi tiap file dan folder.
4. Data lineage: kolom sumber -> clean_data -> dimensi/fakta -> VIEW -> visual dashboard (tabel).
5. Detail ETL: tiap langkah transformasi, teknik vectorized yang dipakai, alasan keputusan (imputasi vs drop), tabel before vs after, hasil benchmark vektorisasi.
6. Desain warehouse: konseptual, logis, fisik, grain, star schema (Mermaid), PK/FK, role-playing dimension, kamus data ringkas.
7. Layer SQL: urutan eksekusi, idempotency, validasi dan hasilnya, daftar query analitik.
8. Layer dashboard: arsitektur Streamlit, VIEW yang dipakai, slicer, KPI, pemetaan measure SQL -> DAX.
9. Konfigurasi (.env), prasyarat, runbook dari nol (perintah persis), troubleshooting.
10. Asumsi dan keputusan desain (mata uang, aturan harga/satuan, penyelesaian tanggal ambigu), keterbatasan data, usulan pengembangan.
11. Pemetaan komponen proyek ke rubrik dosen (komponen, bobot, file bukti).
12. Daftar pekerjaan manual yang tersisa (screenshot, PDF, Google Drive Anyone-with-link Viewer).
Semua angka di dokumen ini diambil dari log run terakhir. Tulis dalam Bahasa Indonesia baku yang natural, tanpa emoji, tanpa kalimat klise.

ATURAN KERAS (berlaku semua tahap)
1. Dimensi dan fakta dibentuk murni dengan SQL; Python berhenti di clean_data; dashboard hanya baca.
2. Nama tabel/kolom konsisten di semua file.
3. SQL idempotent. clean_data lewat DDL eksplisit.
4. Jangan ngarang angka. Semua angka berasal dari run nyata. Kalau belum dijalankan, bilang belum.
5. Kode bersih: nama jelas, fungsi kecil, komentar hanya untuk alasan keputusan, tanpa emoji, tanpa over-engineering.
6. Keputusan ambigu: pilih yang paling masuk akal, catat di report_notes.md, jangan berhenti nanya kecuali bener-bener buntu.
7. Data berisi nama perusahaan saja (bukan data pribadi), tapi jangan commit .env atau kredensial.

OUTPUT TIAP TAHAP
Singkat: file yang dibuat/diubah/dihapus, hasil verifikasi (angka dari run), masalah kalau ada. Jangan ulang isi kode di chat.

Mulai dari tahap 0.