# Kamus Data MSC

## Sumber dan Profil

| Atribut | Hasil run |
|---|---|
| Sumber | `data_kotor_ekspor_impor_msc.csv` |
| Ukuran raw | 306 baris × 28 kolom, CRLF |
| Periode `shipment_date` clean | 2026-01-01–2026-06-28 |
| Clean / reject / duplikat identik | 271 / 29 / 6 |
| Rekonsiliasi | 306 = 271 + 29 + 6 |
| Unit clean | 178 baris `ton`, 93 baris `kg` |
| Harga | Tidak ada metadata mata uang atau basis harga |

## `clean_data`

Satu baris per `shipment_id` unik setelah deduplikasi. Dibuat ulang oleh ETL menggunakan DDL `sql/01_clean_data_ddl.sql`.

| Kolom | Tipe PostgreSQL | Null | Arti |
|---|---|---:|---|
| `clean_id` | BIGINT identity | Tidak | Surrogate key staging |
| `shipment_id` | VARCHAR(40) | Tidak | ID business key sumber, unik |
| `shipment_date` | DATE | Tidak | Tanggal shipment hasil resolusi |
| `customer_id`, `customer_name`, `customer_type` | VARCHAR | Tidak | Customer; type disimpan per shipment karena berubah antarbaris |
| `product_id`, `product_name`, `category` | VARCHAR | Tidak | ID/label produk; nilai ID kosong memakai `UNKNOWN` |
| `packaging` | VARCHAR(60) | Tidak | Kemasan; kosong menjadi `Tidak Diketahui` |
| `qty_asli` | NUMERIC(18,3) | Tidak | Kuantitas dalam satuan sumber |
| `unit_asli` | VARCHAR(20) | Tidak | Ejaan satuan sumber untuk jejak audit |
| `unit` | VARCHAR(10) | Tidak | Satuan kanonik `ton` atau `kg` |
| `qty_ton` | NUMERIC(18,3) | Tidak | Volume dalam ton; kg dibagi 1000, MT setara ton |
| `unit_price` | NUMERIC(18,2) | Tidak | Harga numerik dengan basis dan mata uang tidak diketahui |
| `total_nilai` | NUMERIC(24,2) | Tidak | `qty_asli × unit_price`; nominal indikatif |
| `vessel_id`, `vessel_name`, `shipping_line` | VARCHAR | Tidak | Kapal dan perusahaan pelayaran kanonik |
| `origin_port`, `origin_city` | VARCHAR | Tidak | Pelabuhan/kota asal; port dikanonisasi menjadi 9 nama |
| `destination_port`, `destination_country` | VARCHAR | Tidak | Pelabuhan dan negara tujuan |
| `etd`, `eta` | DATE | Tidak | Tanggal rencana keberangkatan/kedatangan |
| `docking_date` | DATE | Ya | Tanggal docking aktual; kosong tidak diimputasi |
| `status`, `membership_status` | VARCHAR | Tidak | Status; kosong diisi `Tidak Diketahui`; membership tidak stabil per customer |
| `day_name`, `month_name`, `quarter`, `year` | VARCHAR/SMALLINT | Tidak | Kalender diturunkan kembali dari `shipment_date` |
| `lead_time_hari` | INTEGER | Tidak | `eta - etd`; dapat negatif bila sumber bertentangan |
| `delay_hari` | INTEGER | Ya | `docking_date - eta`; nilai negatif dipertahankan |
| `is_ontime` | BOOLEAN | Ya | TRUE bila delay ≤ 0; NULL tanpa docking date |

## Dimensi

| Tabel | Kolom utama | Grain dan jumlah run |
|---|---|---|
| `dim_date` | `date_key` PK, `tanggal`, `hari`, `bulan`, `nama_bulan`, `kuartal`, `tahun`, `nama_hari`, `is_weekend` | Satu hari kalender; 365 hari 2026 + 1 sentinel tidak diketahui (366 baris) |
| `dim_customer` | `customer_key` PK, `customer_id` UNIQUE, `customer_name` | Satu customer; 16 baris termasuk sentinel |
| `dim_product` | `product_key` PK, `product_id` UNIQUE, `product_name`, `category` | Satu product ID; 23 baris termasuk sentinel |
| `dim_vessel` | `vessel_key` PK, `vessel_id` UNIQUE, `vessel_name`, `shipping_line` | Satu kapal; 13 baris termasuk sentinel |
| `dim_origin_port` | `origin_port_key` PK, `origin_port` UNIQUE, `origin_city` | Satu port asal; 10 baris termasuk sentinel |
| `dim_destination_port` | `destination_port_key` PK, `destination_port` UNIQUE, `destination_country` | Satu port tujuan; 13 baris termasuk sentinel |
| `dim_status` | `status_key` PK, `status` UNIQUE | Satu status kanonik; 5 baris |
| `dim_packaging` | `packaging_key` PK, `packaging` UNIQUE | Satu kemasan kanonik; 6 baris termasuk sentinel |

Nama hari/bulan kalender dibuat melalui CASE SQL eksplisit dalam Bahasa Indonesia. Tidak bergantung pada locale PostgreSQL.

## `fact_shipment`

Grain: satu baris per `shipment_id`; 271 baris pada run terakhir. `shipment_id` adalah degenerate dimension dan UNIQUE.

| Kelompok | Kolom |
|---|---|
| PK | `fact_shipment_key` |
| FK | `shipment_date_key`, `etd_key`, `eta_key`, `docking_date_key`; `customer_key`, `product_key`, `vessel_key`, `origin_port_key`, `destination_port_key`, `status_key`, `packaging_key` |
| Atribut transaksi | `shipment_id`, `customer_type`, `membership_status` |
| Measure | `qty_asli`, `unit_asli`, `unit`, `qty_ton`, `unit_price`, `total_nilai`, `lead_time_hari`, `delay_hari`, `is_ontime` |

Tanggal docking yang tidak tersedia menggunakan FK sentinel `dim_date.date_key = 0`, sementara measure `delay_hari` dan `is_ontime` tetap NULL.

## VIEW Dashboard

- `vw_shipment_detail`: baris shipment dengan label dimensi dan empat tanggal.
- `vw_kpi_total`: shipment, ton, nominal, on-time rate, rata-rata delay.
- `vw_monthly_trend`: agregat bulanan.
- `vw_destination_summary`, `vw_product_summary`, `vw_status_summary`.
- `vw_vessel_performance`, `vw_route_performance`, `vw_insight_data`.
