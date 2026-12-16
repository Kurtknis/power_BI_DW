# Bahan Narasi Laporan SIF307 — Data Warehouse MSC

**Penulis:** Muhammad Raihan Akbar, NIM 2025081051, Sistem Informasi UPJ, kelas SIF-A/B

**Mata kuliah:** SIF307 Data Warehouse
**Dosen:** Dr. Cahyono Budy Santoso

## BAB I — Pendahuluan (5%)

### 1.1 Latar Belakang

Pengiriman ekspor-impor melalui kapal dan pelabuhan melibatkan volume, jadwal keberangkatan, estimasi kedatangan, realisasi docking, kapal, produk, serta tujuan lintas negara. CSV MSC yang dianalisis mencakup semester pertama 2026, tetapi format tanggal, satuan, kategori, nama pelabuhan, dan beberapa measure belum konsisten. Data warehouse diperlukan agar perbandingan volume, tujuan, produk, dan ketepatan waktu dapat dilakukan dengan aturan yang terdokumentasi.

### 1.2 Rumusan Masalah dan Tujuan

Proyek ini menjawab bagaimana data mentah dibersihkan secara dapat diulang, bagaimana grain shipment dan star schema dibentuk, negara/kategori mana yang menerima volume terbesar, serta bagaimana keterlambatan bervariasi menurut kapal dan rute. Hasilnya berupa pipeline Python ke `clean_data`, warehouse PostgreSQL yang dibentuk murni dengan SQL, VIEW untuk dashboard, dan bukti validasi.

### 1.3 Batasan

Sumber hanya memuat satu semester dan tidak memiliki mata uang, definisi harga, atau kamus bisnis yang otoritatif. Nilai `total_nilai` karena itu merupakan hasil aritmetika nominal, bukan pendapatan dalam IDR/USD. Tidak ada fakta historis untuk mengukur perubahan status customer sebagai SCD.

## BAB II — Raw Data (10%)

### 2.1 Profil Sumber

File `data_kotor_ekspor_impor_msc.csv` berisi 306 baris dan 28 kolom, line ending CRLF. Profil lengkap tersimpan di `logs/raw_profile.txt`. Nilai kosong dihitung setelah trim untuk string kosong/spasi, `-`, `N/A`, `NA`, `nan`, `null`, dan `none`, tanpa membedakan kapitalisasi.

Temuan missing: `customer_name` 22; `product_id` dan `product_name` masing-masing 10; `packaging` 24; `unit_price` 15; `docking_date` 16; `status` 23; `membership_status` 36; `category` 3. Kolom lain tidak missing setelah normalisasi token.

Terdapat 6 baris duplikat identik dan 300 `shipment_id` unik; tidak ditemukan ID kosong. Setelah duplikat identik dikeluarkan, tidak ada duplikat ID non-identik. `qty <= 0` berjumlah 14 (6 nol dan 8 negatif; minimum -4.764), dan 3 nilai qty berada di luar pagar IQR 1,5x. `unit_price <= 0` tidak ditemukan; 15 harga kosong/tidak dapat direkonstruksi. Harga tidak menunjukkan outlier IQR pada sampel yang terisi.

### 2.2 Format dan Relasi

Empat kolom tanggal menggunakan ISO, timestamp ISO, slash, hyphen, dan nama bulan Indonesia. Untuk tiga milestone, audit kandidat tanggal menemukan 221 baris dengan tepat satu urutan valid, 37 masih memiliki lebih dari satu interpretasi valid, 32 tidak mempunyai interpretasi yang memenuhi `ETD <= ETA <= docking_date`, dan 16 tidak lengkap/tidak valid diparse. Untuk `shipment_date`, petunjuk day/month memilih kandidat dengan skor kecocokan tertinggi pada 24 tanggal ambigu; tidak ada tanggal shipment ambigu yang tersisa setelah skor tersebut.

`product_id -> product_name` stabil pada 22 ID yang terisi; label kategori memiliki variasi bahasa/kapitalisasi yang dinormalisasi. `vessel_id -> vessel_name` stabil pada 12 ID. Variasi raw `origin_port -> origin_city` konsisten pada pasangan yang terisi dan menghasilkan 9 pelabuhan kanonik; `destination_port -> destination_country` stabil pada 12 port. `customer_id -> customer_name` stabil pada 10 ID dan memiliki variasi ejaan/kapitalisasi pada 5 ID. `customer_type` dan `membership_status` berubah per baris untuk seluruh 15 customer ID; keduanya tidak diperlakukan sebagai atribut stabil customer.

### 2.3 Harga dan Satuan

Delapan ejaan unit dikelompokkan menjadi `ton` (termasuk MT) dan `kg`; kilogram dikonversi dengan membagi qty dengan 1000. Distribusi unit_price per unit dan per produk tumpang tindih lebar, dengan observasi per produk-periode yang tidak cukup stabil untuk rekonstruksi harga kosong. Tidak ada kolom mata uang atau dasar harga. Asumsi kerja yang dipakai adalah `unit_price` untuk satu unit sebagaimana tercatat pada baris; `total_nilai = qty_asli × unit_price`. Mata uang tetap tidak diketahui dan asumsi ini harus dikonfirmasi ke pemilik data.

## BAB III — ETL Python (25%)

### 3.1 Alur dan Vektorisasi

`src/etl.py` memisahkan `extract`, `transform`, `validate`, dan `load`. CSV dibaca sebagai string; missing token dibersihkan dengan `.str`; tanggal diparse per pola dengan mask regex dan `pd.to_datetime`; normalisasi teks memakai `.str.normalize('NFKD')`, casefold/lower, strip dan regex; ukuran numerik memakai `pd.to_numeric`; kategori berulang memakai `category`; lookup/imputasi menggunakan `map`, `groupby().transform()`, boolean mask dan NumPy. Fuzzy matching tersisa memakai `rapidfuzz.process.cdist`, ambang 90 untuk kategori dan 92 untuk port. Scalar loop hanya dipakai di skrip benchmark, bukan ETL.

Kandidat tanggal ambigu dibandingkan terhadap `day_name` dan `month_name`; kandidat dengan jumlah petunjuk yang cocok lebih banyak dipilih. Tanggal milestone ambigu diperiksa terhadap urutan pelayaran. Hasil unresolved dicatat, bukan disamarkan. Run terakhir menemukan 77 baris ambigu milestone yang memperoleh urutan unik, 36 tetap punya beberapa urutan valid, 32 tidak punya urutan valid, dan 16 tidak lengkap (baris docking kosong dipertahankan). Di bawah interpretasi terpilih terdapat 5 `ETA < ETD` dan 34 `docking_date < ETA`. Nilai delay negatif dipertahankan sesuai definisi, sedangkan baris tanpa docking memiliki delay/on-time NULL.

Unit asli dan qty asli disimpan. Nama kapal mempertahankan kapitalisasi MSC; port asal dikanonisasi menjadi 9 nama. Kalender shipment diturunkan kembali; pada 271 baris clean, ketidakcocokan dengan metadata sumber adalah 16 `day_name`, 18 `month_name`, 0 `quarter`, dan 0 `year`.

### 3.2 Penanganan dan Hasil

Enam duplikat identik dibuang. Empat belas qty nol/negatif dan 15 unit_price kosong/tidak terpulihkan ditolak; harga tidak diimputasi karena pola yang dapat dipertanggungjawabkan tidak didukung data. Nama/atribut deskriptif yang hilang diisi dari lookup ID hanya saat kuncinya tersedia, selain itu `Tidak Diketahui`. Baris reject dicatat di `logs/rejected_rows.csv` dengan alasan.

Run terakhir: 306 raw = 271 clean + 29 reject + 6 duplikat identik. Total penghapusan termasuk duplikat 11,44%, sehingga warning ambang 5% muncul. Clean berisi 271 shipment, `SUM(qty_ton) = 283.394,130`, dan `SUM(total_nilai) = 11.869.664.776` satuan nominal sumber. Tidak ada measure invalid atau kolom wajib kosong di database.

### 3.3 Benchmark

`src/benchmark_vectorization.py` membandingkan median tiga run pada 30.600 baris (CSV direplikasi 100 kali):

| Transformasi | Vectorized | Scalar loop | Hasil |
|---|---:|---:|---:|
| Parse tanggal multi-format | 0,412076 dtk | 0,529097 dtk | 1,28× lebih cepat |
| Standardisasi teks NFKD | 0,122828 dtk | 0,038604 dtk | vectorized 0,31×; overhead `.str` lebih tinggi pada uji ini |
| Imputasi nama per customer | 0,030011 dtk | 0,065995 dtk | 2,20× lebih cepat |

Benchmark bukan klaim bahwa setiap operasi `.str` selalu lebih cepat; ia mencatat hasil terukur dan implementasi ETL tetap mengikuti kontrak vectorized.

## BAB IV — Desain Data Warehouse (10%)

### 4.1 Grain dan Model

Grain `fact_shipment` adalah satu baris per `shipment_id` setelah deduplikasi. Business key shipment disimpan sebagai degenerate dimension. Measure meliputi qty asli, volume ton, unit_price, total_nilai, lead time, delay, dan on-time. Desain konseptual dan relasi ada di `docs/star_schema.mmd`.

`dim_date` dipakai untuk shipment date, ETD, ETA, dan docking date. Dimensi lain dipisah karena menggambarkan entitas berbeda: customer, product, vessel/shipping line, origin port, destination port, status, dan packaging. Tipe customer dan membership tetap berada di fakta karena berubah per customer ID.

### 4.2 Implementasi Fisik

Jumlah tabel pada run terakhir: `dim_date` 366 termasuk sentinel (365 hari kalender 2026), `dim_customer` 16, `dim_product` 23, `dim_vessel` 13, `dim_origin_port` 10, `dim_destination_port` 13, `dim_status` 5, `dim_packaging` 6, dan `fact_shipment` 271. Semua dimensi/fakta dibentuk dengan SQL; surrogate key, PK, FK, UNIQUE, CHECK, dan indeks dibuat di `sql/02_dimensions.sql`–`04_constraints.sql`. Nama bulan/hari menggunakan CASE eksplisit Bahasa Indonesia, tidak bergantung locale.

## BAB V — SQL Warehouse dan Analisis (25%)

Urutan: `01_clean_data_ddl.sql` membuat staging eksplisit; Python COPY memuatnya; `02_dimensions.sql`, `03_fact.sql`, dan `04_constraints.sql` membangun warehouse; `05_validation.sql` memvalidasi; `06_analysis_queries.sql` menjalankan 10 analisis; `07_dashboard_views.sql` menyediakan antarmuka read-only.

Validasi terakhir: clean/fact 271/271; duplikat shipment 0; orphan FK 0; FK NULL 0; measure invalid 0; total nominal clean/fact 11.869.664.776/11.869.664.776; volume clean/fact 283.394,130/283.394,130 ton. Rentang kalender dimensi 2026-01-01–2026-12-31. Detail tersedia di `logs/sql_warehouse.log`.

Sepuluh query mencakup tren bulanan, kontribusi negara, top produk, status, keterlambatan rute/kapal, MoM dengan LAG, ranking kategori, running total volume, dan top produk per negara. Contoh run: nilai nominal Juni turun 35,09% terhadap Mei; rute Tanjung Priok–Antwerp memiliki rata-rata delay 116,50 hari pada 2 shipment. Temuan rute perlu dibaca dengan kehati-hatian karena 32 milestone tidak mempunyai urutan tanggal yang valid di seluruh interpretasi kandidat.

## BAB VI — Dashboard dan Analisis (20%)

Dashboard Streamlit satu halaman membaca VIEW dengan SQL parametrik dan cache 10 menit. Lima slicer (bulan, negara tujuan, kategori, status, kapal) memfilter semua KPI, grafik, dan insight. Visual berbeda: line bulanan, bar negara, treemap produk/kategori, donut status, bar delay kapal, heatmap delay rute. KPI: nominal sumber, volume ton, jumlah shipment, on-time rate, dan rata-rata delay.

KPI tanpa filter dicocokkan langsung antara clean, fakta, dan `vw_kpi_total`; semua enam perbandingan jumlah/volume/nilai lulus di `logs/dashboard_check.txt`. Run terakhir: on-time rate 29,41% dengan 255 shipment berdocking terukur; rata-rata delay 8,60 hari. Pengganti Power BI dipilih karena Power BI Desktop tidak tersedia di Linux Mint; penerimaan Streamlit perlu dikonfirmasi dosen. Spesifikasi cadangan dan pemetaan DAX ada di `powerbi/` dan `docs/dashboard_alt.md`.

## BAB VII — Penutup (5%)

Pipeline berhasil mengubah 306 baris raw menjadi 271 shipment clean dan membangun warehouse SQL dengan rekonsiliasi measure/FK yang lulus. Keterbatasan utama adalah 15 harga kosong yang tidak diimputasi, 14 qty tidak valid, mata uang/basis harga tidak tersedia, serta anomali/ambiguitas tanggal yang memengaruhi analisis delay. Pengembangan berikutnya memerlukan kamus harga dan mata uang dari sumber, konfirmasi definisi status/on-time, serta verifikasi kualitas milestone sebelum angka keterlambatan dipakai untuk keputusan operasional.

Brief dosen menyebut Pentaho untuk extract dan cleansing SQL. Implementasi ini memakai Python vectorized sesuai spesifikasi teknis repo; Pentaho bersifat opsional dan perlu dikonfirmasi. Power BI Desktop digantikan Streamlit karena keterbatasan OS, dan hal ini juga perlu dikonfirmasi. Pekerjaan manual tersisa: konfirmasi kelas SIF-A/B, tinjau asumsi, cek screenshot, susun PDF, lalu unggah ke Google Drive dengan akses Anyone-with-link Viewer.
