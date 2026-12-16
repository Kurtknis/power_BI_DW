# Checklist Screenshot Laporan

Simpan bukti visual di `docs/screenshots/`. Pastikan semua gambar menampilkan data aktual dan tidak memuat credential.

## A. Raw Data — BAB II

| File | Bukti | Cara |
|---|---|---|
| `A1_raw_csv_preview.png` | Header dan beberapa contoh format raw | Buka `data_kotor_ekspor_impor_msc.csv` di editor |
| `A2_raw_profile.png` | Profil kolom, missing, pola tanggal, dan duplikat | Buka `logs/raw_profile.txt` |

## B. ETL — BAB III

| File | Bukti | Cara |
|---|---|---|
| `B1_etl_run.png` | Run ETL dan hasil load COPY | Jalankan `.venv/bin/python src/etl.py` |
| `B2_etl_report.png` | Rekonsiliasi, dampak, waktu langkah, warning drop | Buka `logs/etl_report.txt` |
| `B3_rejected_rows.png` | Contoh reject dengan alasan | Buka `logs/rejected_rows.csv` |

## C. Desain Warehouse — BAB IV

| File | Bukti | Cara |
|---|---|---|
| `C1_star_schema.png` | Relasi fakta/dimensi dan empat role-playing date | Render `docs/star_schema.mmd` di Mermaid preview |
| `C2_data_dictionary.png` | Kamus data dan grain fakta | Buka `docs/data_dictionary.md` |

## D. SQL — BAB V

| File | Bukti | Cara |
|---|---|---|
| `D1_validation.png` | Row count, orphan FK, agregat, measure | Buka `logs/sql_warehouse.log` |
| `D2_analysis_month_country.png` | Tren bulanan dan kontribusi negara | Buka Q1/Q2 di `logs/sql_analysis.log` |
| `D3_analysis_delay.png` | Analisis keterlambatan kapal/rute | Buka Q5/Q6 di `logs/sql_analysis.log` |
| `D4_constraints.png` | FK dan CHECK | Query `pg_constraint` untuk `fact_shipment` |

## E. Dashboard — BAB VI

`python scripts/capture_dashboard.py` menghasilkan:

| File | Bukti |
|---|---|
| `D1_dashboard_full.png` | Tampilan dashboard penuh |
| `D2_overview.png` | Header, slicer, dan KPI |
| `D3_composition_and_status.png` | Treemap produk dan donut status |
| `D4_model_and_connection.png` | Model data, row count, koneksi dan asumsi |

Dashboard harus dijalankan lebih dulu dengan `streamlit run dashboard/app.py`. Pastikan KPI tanpa filter cocok dengan `logs/dashboard_check.txt`.

## Pekerjaan Manual

Ambil A1, C1, C2, dan D4 jika layout screenshot otomatis tidak menampilkan konten yang dibutuhkan. Tempelkan bukti ke laporan PDF sesuai BAB II–VI. Setelah finalisasi PDF, unggah ke Google Drive dengan akses Anyone-with-link Viewer.
