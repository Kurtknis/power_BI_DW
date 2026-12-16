# Dashboard Alternatif — Streamlit untuk MSC

## Alasan Pemilihan

Power BI Desktop hanya tersedia di Windows, sedangkan pengembangan dilakukan di Linux Mint. Aplikasi utama menggunakan Streamlit + Plotly dan membaca VIEW PostgreSQL. Perlu konfirmasi dosen bahwa Streamlit diterima; jika `.pbix` diwajibkan, gunakan spesifikasi di `powerbi/` pada Windows.

## Arsitektur

```text
PostgreSQL 16
  -> fact_shipment + dim_*
  -> SQL VIEW (sql/07_dashboard_views.sql)
  -> SQLAlchemy + bind parameters (dashboard/data.py)
  -> Streamlit + Plotly (dashboard/app.py)
```

Semua agregasi dashboard dikerjakan di SQL terhadap `vw_shipment_detail` atau VIEW ringkasan. pandas hanya menerima hasil untuk label, urutan, dan rendering visual. Query memakai parameter `ANY(:filter)`; cache Streamlit memakai TTL 10 menit. Dashboard tidak menulis ke database.

## Pemetaan Measure SQL → DAX

| Measure | SQL / VIEW | DAX di `powerbi/measures.dax` |
|---|---|---|
| Total Nilai Nominal | `SUM(total_nilai)` melalui `vw_kpi_total` | `SUM(fact_shipment[total_nilai])` |
| Total Volume Ton | `SUM(qty_ton)` melalui `vw_kpi_total` | `SUM(fact_shipment[qty_ton])` |
| Jumlah Shipment | `COUNT(*)` melalui `vw_kpi_total` | `DISTINCTCOUNT(fact_shipment[shipment_id])` |
| On-time Rate | `vw_kpi_total.ontime_rate_pct`; shipment tanpa docking dikeluarkan dari denominator | `DIVIDE([OnTimeShipments],[CompletedShipments])` |
| Rata-rata Delay | `AVG(delay_hari)` pada fakta terukur | `AVERAGE(fact_shipment[delay_hari])` |
| Kontribusi Volume | `SUM(qty_ton) / SUM(SUM(qty_ton)) OVER()` | `[Total Volume Ton] / CALCULATE(..., ALL(dim_destination_port))` |

`total_nilai` memakai satuan nominal dari sumber. Mata uang dan basis harga tidak disertakan; jangan beri label IDR/USD.

## Komponen Dashboard

- KPI: total nilai nominal, total volume ton, jumlah shipment, on-time rate, dan rata-rata delay.
- Visual: tren nilai bulanan (line), volume per negara (bar), kategori/produk (treemap), status (donut), rata-rata delay per kapal (bar), serta delay rute kota asal × negara tujuan (heatmap).
- Slicer sidebar: bulan, negara tujuan, kategori, status, dan kapal. Semua query visual, KPI, dan insight menerima filter yang sama.
- Panel insight menghasilkan negara dengan volume tertinggi, kategori teratas, dan rute dengan delay rata-rata terburuk dari query terfilter.
- Expander Model Data menampilkan diagram dan row count tabel; expander Koneksi menampilkan endpoint nonrahasia dan asumsi harga.

## Run dan Screenshot

Jalankan `streamlit run dashboard/app.py`, lalu `python scripts/capture_dashboard.py`. Hasil disimpan di `docs/screenshots/`. KPI tanpa filter diverifikasi melalui `scripts/check_dashboard_kpis.py` dan dicatat di `logs/dashboard_check.txt`.

## Batasan dan Konfirmasi

- Pentaho disebut pada brief dosen untuk extract/cleansing SQL. Implementasi memakai Python vectorized sesuai spesifikasi teknis repo; penggunaan Pentaho opsional dan perlu konfirmasi dosen.
- Power BI Desktop digantikan Streamlit karena keterbatasan Linux; penerimaan pengganti perlu konfirmasi dosen.
- Dashboard menampilkan nilai nominal, bukan pendapatan bermata uang, sampai metadata harga dilengkapi.
