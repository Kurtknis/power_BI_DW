# Dashboard Alternatif — Streamlit (Pengganti Power BI Desktop)

## 1. Latar Belakang

Power BI Desktop hanya tersedia untuk Windows. Karena pengembangan dilakukan di Linux Mint,
dashboard dibangun menggunakan Streamlit + Plotly yang berjalan sebagai aplikasi web lokal.
Koneksi ke PostgreSQL warehouse tetap sama; tidak ada perubahan skema atau logika pembentukan
dimensi/fakta.

> Catatan: Jika dosen mewajibkan file `.pbix`, kerjakan di mesin Windows menggunakan
> `powerbi/measures.dax` dan `powerbi/dashboard_spec.md` yang sudah tersedia sebagai spesifikasi
> lengkap. File-file tersebut tetap dipertahankan di repo.

---

## 2. Arsitektur Koneksi

```
PostgreSQL (port 5433)
  └── fact_penjualan + 4 dim
        └── 10 VIEW (sql/07_dashboard_views.sql)
              └── SQLAlchemy engine (dashboard/data.py)
                    └── pandas DataFrame (hanya formatting)
                          └── Plotly figure
                                └── Streamlit (localhost:8501)
```

Aliran data:
- Semua agregasi dilakukan di SQL (VIEW + query parametrik dengan bind params).
- Python/pandas hanya menerima hasil query dan melakukan format angka serta construct Plotly figure.
- Cache `st.cache_data` TTL 10 menit agar tidak ada query berulang.

---

## 3. Pemetaan Measure: SQL → DAX

| Measure | Query SQL (VIEW / kolom) | DAX (powerbi/measures.dax) |
|---|---|---|
| Total Revenue | `SELECT SUM(fp.total_harga) FROM fact_penjualan fp JOIN ...` | `Total Revenue = SUM(fact_penjualan[total_harga])` |
| Total Transaksi | `SELECT COUNT(*) FROM fact_penjualan fp JOIN ...` | `Total Transaksi = COUNTROWS(fact_penjualan)` |
| AOV (Average Order Value) | `SELECT ROUND(AVG(fp.total_harga),0)` | `AOV = DIVIDE([Total Revenue],[Total Transaksi],0)` |
| Revenue MoM % | `LAG(revenue) OVER (ORDER BY tahun,bulan)` di `vw_kpi_per_bulan` | `Revenue MoM % = DIVIDE(RevBulanIni - RevBulanLalu, RevBulanLalu)` via `DATEADD(-1,MONTH)` |
| Revenue YTD | Akumulasi `SUM() OVER (PARTITION BY tahun ORDER BY tanggal)` di `06_analysis_queries.sql` Q8 | `Revenue YTD = TOTALYTD([Total Revenue], dim_tanggal[tanggal])` |
| Revenue YoY % | `(rev_2024 - rev_2023) / rev_2023 * 100` di `vw_insight_data` | `Revenue YoY % = DIVIDE([Total Revenue]-[Revenue Tahun Lalu],[Revenue Tahun Lalu])` |
| Revenue % dari Total | `SUM(fp.total_harga)*100.0 / SUM(SUM(fp.total_harga)) OVER ()` di `vw_revenue_saluran` | `Revenue % dari Total = DIVIDE([Total Revenue], CALCULATE([Total Revenue],ALL(fact_penjualan)))` |
| Total Qty | `SELECT SUM(fp.qty) FROM fact_penjualan fp JOIN ...` | `Total Qty = SUM(fact_penjualan[qty])` |
| Avg Harga Satuan | `SELECT ROUND(AVG(fp.harga_satuan),0)` | `Avg Harga Satuan = AVERAGE(fact_penjualan[harga_satuan])` |

---

## 4. Komponen Dashboard (Pemetaan ke Brief Dosen)

### 4.1 KPI Cards (requirement: minimal 3)

| Card | Measure SQL | Delta |
|---|---|---|
| Total Revenue | `vw_kpi_total.total_revenue` | MoM % dari `vw_kpi_per_bulan.mom_pct` |
| Total Transaksi | `vw_kpi_total.total_transaksi` | MoM % hitung manual dari 2 baris terakhir |
| AOV | `vw_kpi_total.aov` | — |
| Total Qty | `vw_kpi_total.total_qty` | Label statis |

### 4.2 Grafik (requirement: minimal 5, jenis berbeda)

| # | Jenis | Judul | Data |
|---|---|---|---|
| G1 | Line/area chart | Revenue Bulanan Tumbuh di Kuartal Q3 Tiap Tahun | `vw_kpi_per_bulan` |
| G2 | Bar horizontal | Alas Kaki Mendominasi Revenue di Semua Filter | `vw_revenue_kategori` |
| G3 | Donut chart | Ketiga Saluran Berkontribusi Setara (~33%) | `vw_revenue_saluran` |
| G4 | Bar horizontal | Tangerang Selatan Jauh di Atas Kota Lain | `vw_revenue_kota` |
| G5 | Heatmap | Rabu–Jumat Paling Aktif; Puncak di September | `vw_heatmap_hari_bulan` |
| T1 | Tabel | Top-10 Produk berdasarkan Revenue (konteks filter aktif) | `vw_top_produk` |

### 4.3 Slicer (requirement: minimal 2)

| # | Kolom | Jenis |
|---|---|---|
| S1 | `dim_tanggal.tahun` | Multiselect |
| S2 | `dim_produk.kategori` | Multiselect |
| S3 | `dim_pelanggan.kota` | Multiselect |
| S4 | `dim_saluran.saluran` | Multiselect |

Semua slicer diimplementasikan sebagai bind params (`ANY(:param)`) dalam klausa WHERE — tidak ada
injeksi string ke SQL.

### 4.4 Panel Insight Bisnis (requirement: minimal 3 insight dari query yang sama)

| # | Temuan | Angka | Rekomendasi |
|---|---|---|---|
| I1 | Kategori Alas Kaki mendominasi | Rp 846,9 jt; produk #1 Sepatu Pantofel Rp 383,6 jt | Prioritaskan stok dan promosi |
| I2 | Tangerang Selatan menyumbang 33,8% revenue | Rp 1.139.082.000 | Ekspansi ke Bekasi/Depok/Bogor |
| I3 | Revenue 2024 turun 3,5% vs 2023 | 2023: Rp 1,713 M → 2024: Rp 1,653 M | Kampanye promosi menjelang September |

Semua angka dihitung dari `vw_insight_data` — tidak ada teks hardcode.

### 4.5 Expander Model Data

Menampilkan kode Mermaid dari `docs/star_schema.mmd` (paste ke mermaid.live untuk render visual),
tabel relasi (FK, PK, kardinalitas), dan ukuran tiap tabel.

Setara dengan **Model View** di Power BI Desktop.

### 4.6 Expander Koneksi

Menampilkan host, port, database, user (tanpa password).
Setara dengan dialog **Get Data → PostgreSQL** di Power BI Desktop.

---

## 5. Cara Menjalankan

```bash
# Pastikan PostgreSQL instance berjalan
/usr/lib/postgresql/16/bin/pg_ctl -D ~/pgdata_dw status

# Aktifkan venv dan jalankan dashboard
cd ~/Datawarehouse
source .venv/bin/activate
streamlit run dashboard/app.py
# Buka: http://localhost:8501
```

Untuk capture screenshot otomatis (setelah dashboard berjalan):

```bash
python scripts/capture_dashboard.py
# Output: docs/screenshots/D1_dashboard_full.png ... D10_slicer_tahun_aktif.png
```

---

## 6. Keterbatasan Dibanding Power BI Desktop

| Fitur | Power BI Desktop | Streamlit |
|---|---|---|
| Format file laporan | `.pbix` (diterima dosen) | Tidak ada file laporan biner |
| Export PDF bawaan | Ada | Perlu print dari browser |
| Drill-through | Ada | Tidak diimplementasikan |
| Mobile layout | Ada | Responsif terbatas |
| Deployment ke Power BI Service | Ada | Perlu server sendiri |

> **Jika dosen mewajibkan `.pbix`:** Ikuti `powerbi/dashboard_spec.md` di mesin Windows,
> import `powerbi/measures.dax` sebagai DAX measures, dan connect ke PostgreSQL
> yang sama (`localhost:5433`).
