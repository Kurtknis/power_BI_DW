# Screenshot Checklist — Toko Maju Data Warehouse (SIF307)

Ambil screenshot sesuai urutan di bawah. Simpan di folder `docs/screenshots/` dengan nama file yang tertera.
Semua screenshot harus menampilkan konten nyata (bukan placeholder).

---

## Bagian A — Raw Data & Profiling (BAB IV)

| # | Nama File | Apa yang Di-capture | Sumber / Perintah |
|---|---|---|---|
| A1 | `raw_csv_preview.png` | 10–20 baris pertama `transaksi_raw.csv` menampilkan berbagai format kotor | Buka di Excel / VS Code; pastikan kolom tanggal, harga format campur terlihat |
| A2 | `raw_profile_missing.png` | Bagian MISSING VALUE dari `logs/raw_profile.txt` | `cat logs/raw_profile.txt` lalu scroll ke seksi MISSING VALUE |
| A3 | `raw_profile_duplikat.png` | Bagian DUPLIKAT dari `logs/raw_profile.txt` | Sama seperti A2, seksi DUPLIKAT |
| A4 | `raw_profile_kategori.png` | Distribusi nilai kolom KATEGORI (menampilkan typo) | Sama seperti A2, seksi KOLOM KATEGORI |

---

## Bagian B — ETL (BAB IV)

| # | Nama File | Apa yang Di-capture | Sumber / Perintah |
|---|---|---|---|
| B1 | `etl_run_terminal.png` | Output terminal saat menjalankan `python src/etl.py` | Jalankan: `python src/etl.py` |
| B2 | `etl_report.png` | Isi lengkap `logs/etl_report.txt` | `cat logs/etl_report.txt` |
| B3 | `clean_data_psql.png` | Query verifikasi clean_data di psql (row count, date range, mismatch) | `SELECT COUNT(*), MIN(tanggal), MAX(tanggal), SUM(CASE WHEN total_harga != harga_satuan * qty THEN 1 ELSE 0 END) AS mismatch FROM clean_data;` |

---

## Bagian C — SQL Warehouse (BAB V)

| # | Nama File | Apa yang Di-capture | Sumber / Perintah |
|---|---|---|---|
| C1 | `sql_dim_tables.png` | Daftar tabel dan row count di psql | `SELECT schemaname, tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename;` |
| C2 | `sql_validation_output.png` | Seluruh output `05_validation.sql` (semua pelanggaran = 0) | `logs/sql_warehouse.log` atau jalankan ulang `psql -f sql/05_validation.sql` |
| C3 | `sql_constraints.png` | Daftar FK dan CHECK constraint pada fact_penjualan | `SELECT conname, contype, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'fact_penjualan'::regclass ORDER BY conname;` |
| C4 | `sql_q2_kategori.png` | Hasil Q2: revenue per kategori | `logs/sql_analysis.log` atau jalankan ulang query Q2 |
| C5 | `sql_q6_mom.png` | Hasil Q6: revenue MoM growth (CTE + LAG) | `logs/sql_analysis.log` atau jalankan ulang query Q6 |
| C6 | `sql_q7_ranking.png` | Hasil Q7: ranking produk dalam kategori (RANK window) | `logs/sql_analysis.log` atau jalankan ulang query Q7 |

---

## Bagian D — Dashboard Web (BAB VI)

> **Power BI Desktop tidak tersedia di Linux Mint.** Bagian ini menggunakan dashboard web
> berbasis Streamlit + Plotly sebagai tool pengganti. Spesifikasi Power BI tetap tersedia
> di `powerbi/dashboard_spec.md` dan `powerbi/measures.dax` untuk dikerjakan di Windows
> jika dosen mewajibkan file `.pbix`.
>
> Screenshot D1–D10 diambil otomatis oleh `scripts/capture_dashboard.py` menggunakan
> Playwright + Google Chrome headless. File tersimpan di `docs/screenshots/`.

| # | Nama File | Apa yang Di-capture | Setara Power BI | Status |
|---|---|---|---|---|
| D1 | `D1_dashboard_full.png` | Halaman dashboard penuh (semua visual, filter default) | Report view penuh | Otomatis ✓ |
| D2 | `D2_kpi_cards.png` | 4 KPI card (Revenue, Transaksi, AOV, Qty) + badge delta MoM | KPI card visual | Otomatis ✓ |
| D3 | `D3_tren_bulanan.png` | Line/area chart tren revenue bulanan 2023 vs 2024 | Line chart | Otomatis ✓ |
| D4 | `D4_bar_kategori.png` | Bar horizontal revenue per kategori produk | Bar chart | Otomatis ✓ |
| D5 | `D5_distribusi.png` | Donut saluran + bar kota + heatmap hari×bulan | Pie chart + map + matrix | Otomatis ✓ |
| D6 | `D6_tabel_produk.png` | Tabel top-10 produk berdasarkan revenue | Table visual | Otomatis ✓ |
| D7 | `D7_insight_bisnis.png` | Panel Insight Bisnis (3 insight dengan angka dari SQL) | — | Otomatis ✓ |
| D8 | `D8_model_data.png` | Expander Model Data (star schema + tabel relasi) | Model view | Otomatis ✓ |
| D9 | `D9_koneksi.png` | Expander Koneksi (host, port, database, user) | Get Data dialog | Otomatis ✓ |
| D10 | `D10_slicer_tahun_aktif.png` | Dashboard saat slicer tahun diaktifkan (filter aktif) | Slicer interaktif | Otomatis ✓ |

Untuk mengambil ulang screenshot:
```bash
# Pastikan dashboard berjalan
streamlit run dashboard/app.py &
# Jalankan capture
python scripts/capture_dashboard.py
```

---

## Catatan Pengambilan Screenshot

- Screenshot A1–C6 diambil manual; pastikan teks terbaca jelas.
- Screenshot D1–D10 diambil otomatis via Playwright — jalankan ulang jika ada update dashboard.
- Resolusi minimal 1280×720; simpan dalam format PNG.
- Screenshot D1 adalah bukti utama BAB VI — pastikan semua visual terisi data dan tidak ada "No data".
