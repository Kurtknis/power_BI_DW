# Data Dictionary — Toko Maju Data Warehouse

Versi: 1.0 | Studi kasus: Penjualan retail fashion "Toko Maju", Tangerang Selatan

---

## Sumber Data

| Atribut | Nilai |
|---|---|
| File mentah | `data/raw/transaksi_raw.csv` |
| Periode data | 2023-01-01 s.d. 2024-12-31 |
| Total baris raw | 4.880 |
| Total baris clean | 4.260 |
| Total dibuang | 620 (12,7%) |

---

## Tabel: clean_data

Tabel staging hasil ETL. Python membaca CSV → membersihkan → memuat ke tabel ini.

| Kolom | Tipe | Nullable | Keterangan |
|---|---|---|---|
| clean_id | SERIAL | NOT NULL | Surrogate key internal ETL, bukan business key |
| transaction_id | VARCHAR(10) | NOT NULL | ID transaksi asli dari sumber; unik setelah cleansing |
| tanggal | DATE | NOT NULL | Tanggal transaksi; rentang 2023-01-01–2024-12-31 |
| nama_produk | VARCHAR(100) | NOT NULL | Nama produk standar; 22 nilai unik |
| kategori | VARCHAR(50) | NOT NULL | Kategori produk; 8 nilai: Aksesori, Alas Kaki, Atasan Pria, Atasan Wanita, Bawahan Pria, Bawahan Wanita, Outerwear, Tas |
| harga_satuan | INTEGER | NOT NULL | Harga per unit dalam rupiah; > 0, ≤ Rp 10.000.000 |
| qty | SMALLINT | NOT NULL | Jumlah unit; > 0 |
| total_harga | INTEGER | NOT NULL | Selalu = harga_satuan × qty; dikoreksi saat ETL |
| nama_pelanggan | VARCHAR(150) | NULL | Nama pelanggan; diisi "Tidak Diketahui" jika kosong di sumber |
| kota | VARCHAR(60) | NOT NULL | Kota pelanggan; 7 nilai: Bekasi, Bogor, Depok, Jakarta Barat, Jakarta Pusat, Jakarta Selatan, Tangerang Selatan |
| metode_bayar | VARCHAR(30) | NOT NULL | 5 nilai: COD, E-Wallet, Kartu Kredit, Transfer Bank, Tunai |
| saluran | VARCHAR(20) | NOT NULL | 3 nilai: Marketplace, Offline, Online |

---

## Tabel: dim_tanggal

Dimensi kalender. Dibuat dari `generate_series` SQL, bukan dari data transaksi.

| Kolom | Tipe | Keterangan |
|---|---|---|
| tanggal_key | INTEGER (PK) | Format YYYYMMDD, contoh: 20230115 |
| tanggal | DATE | Tanggal kalender; UNIQUE |
| hari | SMALLINT | Hari dalam bulan, 1–31 |
| bulan | SMALLINT | Nomor bulan, 1–12 |
| nama_bulan | VARCHAR(15) | Nama bulan Bahasa Indonesia (dari PostgreSQL locale) |
| kuartal | SMALLINT | 1–4 |
| tahun | SMALLINT | 2023 atau 2024 |
| nama_hari | VARCHAR(10) | Senin–Minggu |
| is_weekend | BOOLEAN | TRUE jika Sabtu atau Minggu |
| minggu_tahun | SMALLINT | ISO week number, 1–53 |

**Jumlah baris**: 731 (2023-01-01 s.d. 2024-12-31)

---

## Tabel: dim_produk

Dimensi produk. Grain: kombinasi unik `nama_produk` + `kategori`.

| Kolom | Tipe | Keterangan |
|---|---|---|
| produk_key | SERIAL (PK) | Surrogate key |
| nama_produk | VARCHAR(100) | Nama produk standar |
| kategori | VARCHAR(50) | Kategori produk |

**Jumlah baris**: 22 (22 produk unik)

---

## Tabel: dim_pelanggan

Dimensi pelanggan. Grain: kombinasi unik `nama_pelanggan` + `kota`.

| Kolom | Tipe | Keterangan |
|---|---|---|
| pelanggan_key | SERIAL (PK) | Surrogate key |
| nama_pelanggan | VARCHAR(150) | Nama pelanggan; "Tidak Diketahui" untuk pelanggan anonim |
| kota | VARCHAR(60) | Kota domisili pelanggan |

**Jumlah baris**: 4.125

> Catatan desain: dimensi ini bersifat snapshot — tidak ada SCD (Slowly Changing Dimension) karena sumber data tidak menyediakan riwayat perubahan atribut pelanggan.

---

## Tabel: dim_saluran

Dimensi saluran penjualan. Grain: kombinasi unik `saluran` + `metode_bayar`.

| Kolom | Tipe | Keterangan |
|---|---|---|
| saluran_key | SERIAL (PK) | Surrogate key |
| saluran | VARCHAR(20) | Marketplace, Offline, Online |
| metode_bayar | VARCHAR(30) | COD, E-Wallet, Kartu Kredit, Transfer Bank, Tunai |

**Jumlah baris**: 15 (3 saluran × 5 metode bayar)

---

## Tabel: fact_penjualan

Tabel fakta utama. Grain: satu baris = satu item produk dalam satu transaksi pada satu tanggal.

| Kolom | Tipe | Nullable | Keterangan |
|---|---|---|---|
| penjualan_key | SERIAL (PK) | NOT NULL | Surrogate key fakta |
| tanggal_key | INTEGER (FK) | NOT NULL | → dim_tanggal.tanggal_key |
| produk_key | INTEGER (FK) | NOT NULL | → dim_produk.produk_key |
| pelanggan_key | INTEGER (FK) | NOT NULL | → dim_pelanggan.pelanggan_key |
| saluran_key | INTEGER (FK) | NOT NULL | → dim_saluran.saluran_key |
| transaction_id | VARCHAR(10) | NOT NULL | Degenerate dimension; business key asli |
| harga_satuan | INTEGER | NOT NULL | Measure; harga per unit saat transaksi |
| qty | SMALLINT | NOT NULL | Measure; unit terjual |
| total_harga | INTEGER | NOT NULL | Measure; = harga_satuan × qty |

**Jumlah baris**: 4.260  
**Total revenue**: Rp 3.366.404.000

### Constraint pada fact_penjualan

| Nama | Jenis | Definisi |
|---|---|---|
| fact_penjualan_pkey | PRIMARY KEY | penjualan_key |
| fk_fact_tanggal | FOREIGN KEY | tanggal_key → dim_tanggal |
| fk_fact_produk | FOREIGN KEY | produk_key → dim_produk |
| fk_fact_pelanggan | FOREIGN KEY | pelanggan_key → dim_pelanggan |
| fk_fact_saluran | FOREIGN KEY | saluran_key → dim_saluran |
| chk_fact_total | CHECK | total_harga = harga_satuan × qty |
| chk_fact_harga | CHECK | harga_satuan > 0 AND qty > 0 |

---

## Masalah Data yang Ditemukan di Sumber (Sintetis)

| Masalah | Jumlah | Penanganan |
|---|---|---|
| Baris duplikat identik | 54 | Dihapus (keep first) |
| Transaction ID dobel | 26 | Dihapus (keep first) |
| Tanggal di luar rentang (masa depan) | 48 | Dihapus |
| Harga satuan ≤ 0 | 24 | Dihapus |
| Qty ≤ 0 | 48 | Dihapus |
| Harga outlier > Rp 10 juta | 13 | Dihapus |
| Total harga mismatch | 108 | Dikoreksi (recalculate) |
| Kategori/kota NULL atau tidak dikenali | 275 | Dihapus |
| Metode bayar NULL | 132 | Dihapus |
| Nama pelanggan NULL | 136 | Diisi "Tidak Diketahui" |
