# Materi Presentasi — Data Warehouse Pengiriman MSC

**SIF307 Data Warehouse**  
Muhammad Raihan Akbar · 2025081051 · Sistem Informasi UPJ · Kelas SIF-A/B  
Semester I 2026 · Dosen: Dr. Cahyono Budy Santoso

> Angka pada materi ini mengikuti run terakhir yang tercatat di folder `logs/`. `total_nilai` adalah nominal sumber; mata uang tidak tersedia dan tidak boleh disebut Rupiah/USD.

---

## Slide 1 — Data Warehouse Pengiriman MSC

**Dari CSV operasional ke analisis shipment yang terukur**

- Sumber: pengiriman MSC dari pelabuhan Indonesia ke tujuan internasional.
- Periode data: semester I 2026.
- Pipeline: CSV → Python ETL → PostgreSQL → SQL warehouse → VIEW → Streamlit.

**Narasi:** Presentasi menjelaskan cara mengubah data pengiriman yang belum konsisten menjadi model analitik, serta mengapa vectorization dipakai pada tahap pembersihan.

---

## Slide 2 — Tujuan Bisnis

- Memahami perubahan volume dan nilai nominal per bulan.
- Membandingkan tujuan dan kategori produk.
- Menilai keterlambatan menurut kapal dan rute.
- Memastikan hasil dashboard dapat direkonsiliasi ke data warehouse.

**Pertanyaan utama:** Tujuan dan kategori mana yang menerima volume terbesar, kapan aktivitas paling tinggi, dan bagaimana kualitas tanggal memengaruhi analisis keterlambatan?

---

## Slide 3 — Data Sumber dan Kualitas

- 306 baris × 28 kolom, line ending CRLF.
- 300 `shipment_id` unik; 6 baris duplikat identik.
- Missing penting: `unit_price` 15, `docking_date` 16, `customer_name` 22, `status` 23, `membership_status` 36.
- `qty <= 0`: 14 baris; `unit_price <= 0`: tidak ditemukan.
- Tanggal, unit, kategori, nama perusahaan, dan pelabuhan memiliki variasi format/ejaan.

**Visual yang disarankan:** tampilkan cuplikan CSV mentah di samping ringkasan missing dan duplikat dari `logs/raw_profile.txt`.

---

## Slide 4 — Arsitektur Sistem

```mermaid
flowchart LR
    A[CSV MSC] --> B[Audit read-only]
    B --> B1[raw_profile.txt]
    A --> C[ETL: extract]
    C --> D[transform vectorized]
    D --> E[validate + reject rows]
    E --> F[01_clean_data_ddl.sql]
    F --> G[COPY FROM STDIN]
    G --> H[(PostgreSQL clean_data)]
    E --> I[etl_report + rejected_rows]
    H --> J[02_dimensions.sql]
    J --> K[(dim_*)]
    H --> L[03_fact.sql]
    K --> L
    L --> M[(fact_shipment)]
    M --> N[04 constraints / indexes]
    M --> O[05 validation]
    M --> P[06 analysis queries]
    M --> Q[07 read-only VIEWs]
    Q --> R[Streamlit + parameterized SQL]
    R --> S[Plotly dashboard]
    O --> T[validation + KPI logs]
    P --> U[sql_analysis.log]
    S --> V[screenshots + docs]
```

- Audit dan ETL adalah dua proses terpisah: audit hanya membaca sumber; ETL menghasilkan clean table dan bukti reject.
- Python berhenti setelah `clean_data`; seluruh `dim_*`, fakta, constraints, analisis, dan VIEW dibuat murni dengan SQL.
- Dashboard hanya membaca VIEW/query parametrik; KPI dan grafik tidak menyimpan transformasi balik ke database.

---

## Slide 5 — Komponen dan Tanggung Jawab

| Lapisan | Komponen | Tanggung jawab | Output/kontrak |
|---|---|---|---|
| Sumber | `data_kotor_ekspor_impor_msc.csv` | Data shipment mentah | 306 row, 28 kolom |
| Audit | `src/audit_msc_raw.py` | Profil missing, format, relasi, measure, harga | `logs/raw_profile.txt`; sumber tidak diubah |
| ETL Python | `src/etl.py` | Extract, transform, validate, load | Hanya staging `clean_data` |
| Staging | `sql/01_clean_data_ddl.sql` | Menentukan tipe, PK, UNIQUE, CHECK | Tabel bersih dengan 35 field analitik |
| Warehouse SQL | `sql/02`–`04` | Membentuk dimensi/fakta dan integritas | `dim_*`, `fact_shipment` |
| Analisis SQL | `sql/05`–`07` | Validasi, query bisnis, VIEW dashboard | Log terukur dan kontrak read-only |
| Aplikasi | `dashboard/app.py`, `data.py`, `theme.py` | Filter, query, KPI, visual | Streamlit + Plotly di port 8501 |
| Bukti | `scripts/`, `logs/`, `docs/` | Benchmark, KPI check, screenshot, laporan | Hasil yang bisa ditinjau ulang |

**Batas ownership:** Python tidak membentuk dimensi/fakta; SQL tidak membersihkan CSV; dashboard tidak melakukan agregasi bisnis di pandas.

---

## Slide 6 — Urutan Kerja Saat Pipeline Dijalankan

1. **Audit:** `src/audit_msc_raw.py` membaca CSV dan menulis profil; tidak menulis ke PostgreSQL.
2. **ETL in-memory:** `extract()` membaca string, `transform()` membersihkan dan membentuk reject, `validate()` memastikan ID/measure/rekonsiliasi.
3. **Load staging:** hanya setelah validasi, ETL menjalankan DDL eksplisit, menulis reject CSV, dan mengirim clean rows melalui `COPY FROM STDIN` dalam transaksi PostgreSQL.
4. **Dimensi:** `sql/02_dimensions.sql` membangun kalender dari min/max seluruh tanggal shipment/milestone dan lookup dimensi dari `clean_data`.
5. **Fakta:** `sql/03_fact.sql` join clean rows ke semua dimensi; satu `shipment_id` menjadi satu row fakta.
6. **Kualitas/analitik:** `04` menambah FK/check/index; `05` memeriksa hasil; `06` menjalankan sepuluh query.
7. **Konsumsi:** `07` membuat VIEW; Streamlit membaca VIEW dengan filter terikat parameter, cache 10 menit, lalu merender KPI/grafik.

**Runbook:** perintah dijalankan berurutan dari root repository menggunakan host/port/database/user dari `.env`. Tidak ada scheduler otomatis; `README.md` menjadi urutan operasional.

---

## Slide 7 — Kontrak, Konfigurasi, dan Penanganan Gagal

- **Konfigurasi:** `.env` menyediakan `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`; `.gitignore` mengecualikan `.env`, `.venv/`, dan cache.
- **Kontrak staging:** shipment ID unik; qty/harga harus positif; `total_nilai = qty_asli × unit_price`; kilogram dikonversi ke ton; kolom deskriptif tak dikenal tetap eksplisit.
- **Rekonsiliasi baris:** `raw = clean + rejected + duplikat identik`; run terakhir `306 = 271 + 29 + 6`.
- **Batas transaksi:** transform dan validasi dilakukan sebelum load; DDL/COPY berlangsung dalam transaksi; SQL warehouse dijalankan dengan `psql -v ON_ERROR_STOP=1`.
- **Pengawasan:** `etl_report`, `rejected_rows`, `sql_warehouse`, `sql_analysis`, dan `dashboard_check` merekam hasil aktual.
- **Keterbatasan operasional:** instance PostgreSQL harus sudah tersedia; pipeline tidak membuat database/role baru dan tidak berpindah port otomatis.
- **Jika gagal:** hentikan urutan pada langkah yang error, cek log terkait, lalu jalankan ulang dari tahap yang sesuai; jangan abaikan validasi count/FK/measure.

**Catatan keamanan:** dashboard memakai query SELECT dan tidak menulis data; kredensial tidak dicetak di UI atau disimpan dalam dokumen/log.

---

## Slide 8 — Apa Itu Vectorization?

**Vectorization** berarti satu operasi diterapkan ke seluruh kolom/array sekaligus, bukan menjalankan logika Python satu baris demi satu baris.

- Loop scalar: ambil nilai baris, periksa unit, hitung satu nilai, ulangi.
- Vectorized: gunakan operasi Series/NumPy pada seluruh kolom; pandas/NumPy menjalankan loop inti di implementasi yang dioptimalkan.
- Manfaat: kode lebih ringkas untuk transformasi kolom, mengurangi overhead pemanggilan Python per baris, dan mudah dikombinasikan dengan mask/lookup.
- Batas: vectorization tidak otomatis selalu lebih cepat; biaya setup dan ukuran data berpengaruh.

**Narasi:** Intinya bukan “tidak ada loop sama sekali”, melainkan tidak membuat loop Python per record untuk mengolah data utama.

---

## Slide 9 — Contoh Vectorized: Konversi Unit

```python
unit_key = normalize_text(frame["unit"])
frame["unit"] = np.select(
    [unit_key.isin(["ton", "mt"]), unit_key.eq("kg")],
    ["ton", "kg"],
    default="unknown",
)
frame["qty_ton"] = np.where(
    frame["unit"].eq("kg"), frame["qty"] / 1000, frame["qty"]
)
```

- Satu mask memilih kilogram; semua kilogram dibagi 1000 dalam satu operasi.
- `MT`, `ton`, dan variasi kapitalisasi distandarkan menjadi `ton`.
- `qty_asli` dan `unit_asli` tetap disimpan untuk jejak audit.
- Hasil clean: 178 baris `ton`, 93 baris `kg`.

---

## Slide 10 — Contoh Vectorized: Tanggal Ambigu

1. Regex mask mengelompokkan format ISO, slash, hyphen, dan nama bulan Indonesia.
2. `pd.to_datetime(..., format=..., errors="coerce")` menghasilkan kandidat tanggal.
3. Untuk tanggal shipment ambigu, kandidat DMY/MDY dibandingkan dengan `day_name` dan `month_name` sumber.
4. Kandidat dengan kecocokan metadata terbanyak dipilih; jika sama, DMY menjadi fallback yang dicatat.
5. ETD, ETA, dan docking diperiksa terhadap urutan pelayaran.

**Hasil:** 24 tanggal shipment ambigu terpilih melalui petunjuk day/month; 0 ambigu shipment date tersisa pada run ETL. Pada milestone, 77 ambiguity terselesaikan oleh urutan, 36 tetap ambigu, 32 tidak punya urutan valid, dan 16 tidak lengkap/tidak valid diparse.

---

## Slide 11 — Tahap ETL

1. **Extract:** baca CSV sebagai string, trim teks, kenali token kosong.
2. **Transform:** hapus duplikat, parse tanggal/measures, konversi unit, normalisasi teks dan kategori.
3. **Lookup/imputasi:** isi atribut dari key yang diketahui bila relasi mendukung; selain itu gunakan `Tidak Diketahui` untuk deskriptif.
4. **Validate:** cek ID unik, measure positif, formula nilai, dan rekonsiliasi.
5. **Load:** jalankan DDL `sql/01_clean_data_ddl.sql`, lalu PostgreSQL `COPY FROM STDIN` dari buffer CSV.

Setiap langkah merekam sebelum, terdampak, sesudah, dampak nilai nominal, dan waktu di `logs/etl_report.txt`.

---

## Slide 12 — Keputusan Data dan Baris Reject

- 6 duplikat identik dibuang.
- 14 baris qty nol/negatif dan 15 harga kosong/tidak dapat direkonstruksi ditolak.
- Harga tidak diimputasi: kestabilan produk-periode tidak cukup kuat untuk rekonstruksi jujur.
- `docking_date` kosong dipertahankan; delay dan on-time tetap NULL.
- 5 baris menghasilkan ETA sebelum ETD; 34 menghasilkan docking sebelum ETA pada interpretasi terpilih. Delay negatif dipertahankan dan dilaporkan.
- Total drop termasuk duplikat 11,44%, sehingga warning ambang 5% muncul.

Baris yang ditolak dan alasannya tersedia di `logs/rejected_rows.csv`.

---

## Slide 13 — Hasil Benchmark Vectorization

CSV 306 baris direplikasi 100 kali menjadi 30.600 baris. Waktu adalah median tiga pengulangan.

| Operasi | Vectorized | Scalar loop | Hasil terukur |
|---|---:|---:|---:|
| Parse tanggal multi-format | 0,412076 dtk | 0,529097 dtk | Vectorized 1,28× lebih cepat |
| Normalisasi teks NFKD | 0,122828 dtk | 0,038604 dtk | Vectorized 0,31×; loop lebih cepat pada uji ini |
| Imputasi nama per customer | 0,030011 dtk | 0,065995 dtk | Vectorized 2,20× lebih cepat |

**Kesimpulan:** vectorization memberi manfaat nyata pada dua transformasi ini, tetapi bukan jaminan semua operasi lebih cepat. Angka benchmark adalah bukti terukur untuk dataset dan lingkungan ini saja.

---

## Slide 14 — Desain Star Schema

**Grain fakta:** satu baris per `shipment_id` setelah deduplikasi.

- `fact_shipment`: measure volume, harga nominal sumber, total nilai, lead time, delay, on-time.
- Dimensi: tanggal, customer, product, vessel, origin port, destination port, status, packaging.
- `shipment_id` adalah degenerate dimension.
- `dim_date` berperan empat kali: shipment date, ETD, ETA, docking date.
- `customer_type` dan `membership_status` tetap di fakta karena berubah per customer ID.

**Jumlah row run terakhir:** fakta 271; tanggal 366 termasuk sentinel; customer 16; product 23; vessel 13; port asal 10; port tujuan 13; status 5; packaging 6.

**Visual yang disarankan:** tampilkan diagram dari `docs/star_schema.mmd`.

---

## Slide 15 — SQL Warehouse dan Validasi

Urutan SQL: `01_clean_data_ddl.sql` → `02_dimensions.sql` → `03_fact.sql` → `04_constraints.sql` → `05_validation.sql` → `06_analysis_queries.sql` → `07_dashboard_views.sql`.

- 11 foreign key, termasuk 4 role-playing tanggal.
- 4 CHECK constraint untuk quantity, harga, formula nilai, dan konversi unit.
- 10 query analitik: GROUP BY, HAVING, CTE, LAG, RANK, running total, top-N, kontribusi negara, rute, dan kapal.
- Calendar name memakai CASE SQL Bahasa Indonesia, tidak bergantung locale PostgreSQL.

**Validasi lulus:** 271 clean = 271 fakta; duplikat shipment 0; orphan FK 0; FK NULL 0; measure invalid 0; SUM ton dan nilai cocok.

---

## Slide 16 — Dashboard Streamlit

- Satu halaman wide dengan lima slicer: bulan, negara tujuan, kategori, status, kapal.
- KPI: nilai nominal sumber, volume ton, jumlah shipment, on-time rate, rata-rata delay.
- Enam visual: tren bulanan, bar negara, treemap produk/kategori, donut status, bar delay kapal, heatmap delay rute.
- Insight dan KPI dihitung SQL; query memakai bind parameters dan cache 10 menit.
- Power BI Desktop tidak tersedia di Linux Mint; Streamlit dipakai sebagai pengganti dan perlu konfirmasi dosen.

**Demo:** buka `http://localhost:8501`, ubah filter negara atau bulan, amati KPI dan seluruh visual.

---

## Slide 17 — Temuan Analitik

- China: 39 shipment, 1.838.330.643 satuan nominal, 15,49% dari total nominal.
- Kategori Arang: volume tertinggi, 47.440,547 ton.
- April: 52 shipment dan 64.437,886 ton, volume bulanan tertinggi.
- Nilai nominal Juni turun 35,09% terhadap Mei; data Juni hanya sampai 28 Juni.
- Status `Delayed`: 81 shipment, rata-rata delay 8,57 hari.
- On-time rate: 29,41% dari 255 shipment dengan docking terukur.

**Catatan:** semua nilai nominal tidak memiliki metadata mata uang.

---

## Slide 18 — Keterbatasan dan Risiko Interpretasi

- Mata uang dan basis harga tidak tersedia; `total_nilai = qty_asli × unit_price` hanya nominal indikatif.
- 32 baris milestone tidak mempunyai urutan valid pada seluruh kandidat tanggal; 37 tetap ambigu di audit raw.
- 5 ETA sebelum ETD dan 34 docking sebelum ETA pada interpretasi ETL terpilih.
- Beberapa rute/kapal memiliki sampel kecil; keterlambatan ekstrem perlu verifikasi sumber.
- Status teks sumber tidak selalu identik dengan perhitungan on-time berbasis tanggal.
- Benchmark terbatas pada 30.600 baris, hardware, interpreter, dan versi library saat run.

**Keputusan desain:** jangan menghapus delay negatif secara otomatis; tampilkan caveat dan minta pemilik data memvalidasi tanggal.

---

## Slide 19 — Penutup dan Pekerjaan Lanjutan

- Pipeline raw-to-dashboard selesai dan dapat diulang dengan konfigurasi `.env`.
- Rekonsiliasi baris: 306 = 271 clean + 29 reject + 6 duplikat.
- Rekonsiliasi warehouse dan seluruh KPI dashboard lulus.
- Konfirmasi ke dosen: penggunaan Python menggantikan Pentaho, Streamlit menggantikan Power BI Desktop, serta kelas SIF-A/B.
- Konfirmasi ke pemilik data: mata uang, price basis, dan interpretasi tanggal.
- Pekerjaan akademik: tinjau screenshot, susun PDF, lalu unggah ke Google Drive dengan akses Anyone-with-link Viewer.

**Bukti run:** `logs/raw_profile.txt`, `logs/etl_report.txt`, `logs/sql_warehouse.log`, `logs/sql_analysis.log`, `logs/dashboard_check.txt`, dan `logs/benchmark_vectorization.txt`.
