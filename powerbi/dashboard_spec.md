# Dashboard Spec — Toko Maju Sales Dashboard

## 1. Koneksi ke PostgreSQL

1. Buka Power BI Desktop → **Get Data** → **PostgreSQL database**.
2. Isi:
   - **Server**: `localhost:5433`
   - **Database**: `datawarehouse`
3. Mode: **Import** (bukan DirectQuery, karena data statis).
4. Credentials: Username `dwuser`, Password *(kosong)*.
5. Pilih tabel: `fact_penjualan`, `dim_tanggal`, `dim_produk`, `dim_pelanggan`, `dim_saluran`.
6. Klik **Load**.

---

## 2. Model Relasi

| From (Many) | Kolom FK | To (One) | Kolom PK | Arah Filter |
|---|---|---|---|---|
| fact_penjualan | tanggal_key | dim_tanggal | tanggal_key | Single (dim → fact) |
| fact_penjualan | produk_key | dim_produk | produk_key | Single (dim → fact) |
| fact_penjualan | pelanggan_key | dim_pelanggan | pelanggan_key | Single (dim → fact) |
| fact_penjualan | saluran_key | dim_saluran | saluran_key | Single (dim → fact) |

Semua relasi `1 : *`, filter mengalir satu arah dari dimensi ke fakta.  
Tidak ada relasi many-to-many atau ambiguous filter path.

---

## 3. Halaman Dashboard (1 halaman)

**Judul halaman**: `Toko Maju — Sales Dashboard 2023–2024`

### 3.1 KPI Cards (baris atas, 3 card)

| # | Label | Measure | Format |
|---|---|---|---|
| C1 | Total Revenue | `Total Revenue` | Rp #,##0 |
| C2 | Total Transaksi | `Total Transaksi` | #,##0 |
| C3 | Average Order Value | `AOV` | Rp #,##0 |

Tambahkan **secondary value** di C1 dan C2 menggunakan `Revenue MoM %` / `Revenue YoY %` untuk konteks perubahan.

---

### 3.2 Visual Utama (5 visual)

#### V1 — Line Chart: Tren Revenue Bulanan
- **Jenis**: Line Chart
- **Sumbu X**: `dim_tanggal[tahun]` + `dim_tanggal[bulan]` (hierarki)
- **Nilai**: `Total Revenue`, `Revenue YTD`
- **Legend**: Tahun (2023 vs 2024)
- **Alasan**: Menampilkan tren musiman dan perbandingan year-over-year dalam satu visual. Dua baris (2023, 2024) memudahkan identifikasi pola berulang.

#### V2 — Bar Chart Horizontal: Revenue per Kategori Produk
- **Jenis**: Horizontal Bar Chart
- **Sumbu Y**: `dim_produk[kategori]` (urut revenue DESC)
- **Sumbu X**: `Total Revenue`
- **Tooltip**: `Total Transaksi`, `Total Qty`, `Revenue % dari Total`
- **Alasan**: Membandingkan kontribusi tiap kategori secara langsung. Horizontal lebih mudah dibaca untuk label teks panjang.

#### V3 — Clustered Column Chart: Transaksi per Saluran per Tahun
- **Jenis**: Clustered Column Chart
- **Sumbu X**: `dim_saluran[saluran]`
- **Nilai**: `Total Transaksi`
- **Legend**: `dim_tanggal[tahun]` (2023 / 2024)
- **Alasan**: Memperlihatkan apakah distribusi saluran (Online/Offline/Marketplace) bergeser antar tahun.

#### V4 — Map / Filled Map: Revenue per Kota
- **Jenis**: Map (bubble) atau tabel visual jika Map tidak tersedia
- **Lokasi**: `dim_pelanggan[kota]`
- **Ukuran bubble / nilai**: `Total Revenue`
- **Alasan**: Visualisasi geografis dominasi Tangerang Selatan vs kota lain di Jabodetabek.

#### V5 — Tabel: Top-10 Produk
- **Jenis**: Table visual
- **Kolom**: `dim_produk[nama_produk]`, `dim_produk[kategori]`, `Total Revenue`, `Total Qty`, `Avg Harga Satuan`
- **Sort default**: `Total Revenue` DESC
- **Conditional formatting**: Data bar pada kolom `Total Revenue`
- **Alasan**: Memberikan detail produk terlaris yang tidak bisa ditangkap chart agregat.

---

### 3.3 Slicer (2 slicer)

| # | Kolom | Jenis Slicer | Interaksi |
|---|---|---|---|
| S1 | `dim_tanggal[tahun]` | Dropdown / Tile | Filter semua visual di halaman |
| S2 | `dim_produk[kategori]` | Checklist vertikal | Filter semua visual di halaman |

Tambahan opsional (jika ruang cukup):
- S3: `dim_saluran[saluran]` — Tile
- S4: `dim_pelanggan[kota]` — Dropdown

---

## 4. Layout Satu Halaman

```
┌─────────────────────────────────────────────────────────────┐
│  [S1: Tahun]   [S2: Kategori]          Toko Maju Dashboard  │
├──────────────┬──────────────┬──────────────────────────────-┤
│  C1 Revenue  │  C2 Trx      │  C3 AOV                       │
├──────────────┴──────────────┴───────────────────────────────┤
│                                                             │
│  V1: Line Chart — Tren Revenue Bulanan (60% lebar)          │
│                                                             │
├─────────────────────────────┬───────────────────────────────┤
│  V2: Bar Chart Kategori     │  V3: Column Saluran/Tahun     │
│       (40% lebar)           │       (30% lebar)             │
├─────────────────────────────┴───────────────────────────────┤
│  V4: Map Kota (35% lebar)   │  V5: Tabel Top-10 Produk      │
│                             │       (65% lebar)             │
└─────────────────────────────┴───────────────────────────────┘
```

---

## 5. Measure yang Digunakan per Visual

| Visual | Measures |
|---|---|
| C1–C3 | Total Revenue, Total Transaksi, AOV, Revenue MoM % |
| V1 | Total Revenue, Revenue YTD |
| V2 | Total Revenue, Total Transaksi, Total Qty, Revenue % dari Total |
| V3 | Total Transaksi |
| V4 | Total Revenue |
| V5 | Total Revenue, Total Qty, Avg Harga Satuan |

---

## 6. Format & Tema

- **Tema**: Minimal / Corporate (warna utama: biru tua `#1F4E79`, aksen: oranye `#F4772E`)
- **Format angka Revenue**: `"Rp " & FORMAT([Total Revenue]/1000000, "0.0") & " Jt"` di card; detail tabel pakai `Rp #,##0`
- **Format persen**: `0.00%`
- **Font**: Segoe UI, 10pt body, 14pt card value

---

## 7. Langkah Screenshot yang Diperlukan

Lihat `docs/screenshot_checklist.md` untuk daftar lengkap screenshot yang perlu diambil.
