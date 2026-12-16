# Spesifikasi Power BI Cadangan — MSC Shipment Intelligence

Power BI Desktop tidak tersedia di Linux Mint. Dokumen ini menjadi jalur cadangan jika dosen meminta file `.pbix`; implementasi utama tetap Streamlit.

## Koneksi

Gunakan koneksi PostgreSQL ke host, port, database, dan user yang sama dengan `.env` lokal. Jangan masukkan password ke repositori. Import `fact_shipment`, seluruh `dim_*`, dan VIEW bila perlu. Model utama dashboard mengonsumsi `vw_shipment_detail`.

## Model Relasi

Grain `fact_shipment`: satu baris per `shipment_id`. Relasikan foreign key fakta ke surrogate key dimensi. `dim_date` berperan sebagai shipment date, ETD, ETA, dan docking date. Untuk pengalaman slicer yang jelas, buat empat salinan role-playing dim_date di model Power BI; alternatifnya, gunakan satu relasi aktif dan tiga relasi inactive dengan `USERELATIONSHIP` di measure khusus.

| Dari fakta | Ke dimensi | Peran |
|---|---|---|
| `shipment_date_key` | `dim_date.date_key` | Tanggal shipment |
| `etd_key` | `dim_date.date_key` | Estimated departure |
| `eta_key` | `dim_date.date_key` | Estimated arrival |
| `docking_date_key` | `dim_date.date_key` | Aktual docking; key 0 berarti tidak diketahui |
| `customer_key` | `dim_customer.customer_key` | Customer |
| `product_key` | `dim_product.product_key` | Produk dan kategori |
| `vessel_key` | `dim_vessel.vessel_key` | Kapal dan shipping line |
| `origin_port_key` | `dim_origin_port.origin_port_key` | Pelabuhan/kota asal |
| `destination_port_key` | `dim_destination_port.destination_port_key` | Pelabuhan/negara tujuan |
| `status_key` | `dim_status.status_key` | Status shipment |
| `packaging_key` | `dim_packaging.packaging_key` | Kemasan |

Arah filter satu arah dari dimensi ke fakta. `customer_type` dan `membership_status` berada di fakta karena audit menemukan nilainya berubah per customer.

## KPI dan Visual

- KPI: Total Nilai Nominal (tanpa simbol mata uang), Total Volume Ton, Jumlah Shipment, On-time Rate, Rata-rata Delay Hari.
- Tren: nilai nominal dan volume bulanan.
- Bar horizontal: volume per negara tujuan dan kategori.
- Treemap: kategori/produk berdasarkan volume.
- Donut: proporsi shipment per status.
- Bar: rata-rata delay per kapal.
- Heatmap: kota asal × negara tujuan dengan rata-rata delay.
- Tabel detail: shipment, tanggal, produk, kapal, rute, status, dan measure.
- Slicer: bulan/kuartal shipment, negara tujuan, kategori, status, dan kapal.

## Measure DAX

Measure minimum tersedia di `powerbi/measures.dax`: Total Nilai Nominal, Total Volume Ton, Jumlah Shipment, On-time Rate %, Rata-rata Delay Hari, dan Kontribusi Volume %. `total_nilai` merupakan perkalian quantity dengan harga sumber; mata uang tidak tersedia dan tidak boleh diformat sebagai IDR/USD.

Tampilan mengikuti Streamlit: palet teal, coral, emas, dan netral; gunakan label unit ton serta label nominal yang menyatakan mata uang tidak diketahui.
