\echo 'Q1: Volume, nilai indikatif, dan on-time per bulan'
SELECT d.tahun, d.bulan, d.nama_bulan, COUNT(*) AS shipments,
       SUM(f.qty_ton) AS qty_ton, SUM(f.total_nilai) AS total_nilai,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment f JOIN dim_date d ON d.date_key = f.shipment_date_key
GROUP BY d.tahun, d.bulan, d.nama_bulan ORDER BY d.tahun, d.bulan;

\echo 'Q2: Kontribusi negara tujuan terhadap total nilai'
SELECT p.destination_country, COUNT(*) AS shipments, SUM(f.total_nilai) AS total_nilai,
       ROUND(100.0 * SUM(f.total_nilai) / NULLIF(SUM(SUM(f.total_nilai)) OVER (), 0), 2) AS contribution_pct
FROM fact_shipment f JOIN dim_destination_port p ON p.destination_port_key = f.destination_port_key
GROUP BY p.destination_country ORDER BY total_nilai DESC;

\echo 'Q3: Sepuluh produk dengan volume ton terbesar'
SELECT p.product_name, p.category, COUNT(*) AS shipments,
       SUM(f.qty_ton) AS qty_ton, SUM(f.total_nilai) AS total_nilai
FROM fact_shipment f JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.product_name, p.category ORDER BY qty_ton DESC LIMIT 10;

\echo 'Q4: Distribusi status dan keterlambatan'
SELECT s.status, COUNT(*) AS shipments,
       COUNT(*) FILTER (WHERE f.is_ontime) AS ontime_shipments,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days,
       MAX(f.delay_hari) AS max_delay_days
FROM fact_shipment f JOIN dim_status s ON s.status_key = f.status_key
GROUP BY s.status ORDER BY shipments DESC;

\echo 'Q5: Rute dengan keterlambatan rata-rata tertinggi, minimal dua kedatangan'
SELECT o.origin_port, d.destination_port, d.destination_country,
       COUNT(*) FILTER (WHERE f.delay_hari IS NOT NULL) AS completed_shipments,
       ROUND(AVG(f.delay_hari), 2) AS avg_delay_days
FROM fact_shipment f
JOIN dim_origin_port o ON o.origin_port_key = f.origin_port_key
JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
WHERE f.delay_hari IS NOT NULL
GROUP BY o.origin_port, d.destination_port, d.destination_country
HAVING COUNT(*) >= 2 ORDER BY avg_delay_days DESC;

\echo 'Q6: Performa keterlambatan per kapal'
SELECT v.vessel_name, v.shipping_line, COUNT(*) AS shipments,
       COUNT(*) FILTER (WHERE f.is_ontime IS TRUE) AS ontime_shipments,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_ontime IS TRUE) /
             NULLIF(COUNT(*) FILTER (WHERE f.is_ontime IS NOT NULL), 0), 2) AS ontime_pct,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment f JOIN dim_vessel v ON v.vessel_key = f.vessel_key
GROUP BY v.vessel_name, v.shipping_line ORDER BY avg_delay_days DESC NULLS LAST;

\echo 'Q7: Perubahan nilai bulanan MoM dengan LAG'
WITH monthly AS (
    SELECT d.tahun, d.bulan, d.nama_bulan, SUM(f.total_nilai) AS total_nilai
    FROM fact_shipment f JOIN dim_date d ON d.date_key = f.shipment_date_key
    GROUP BY d.tahun, d.bulan, d.nama_bulan
), changes AS (
    SELECT *, LAG(total_nilai) OVER (ORDER BY tahun, bulan) AS prior_month_value
    FROM monthly
)
SELECT tahun, bulan, nama_bulan, total_nilai, prior_month_value,
       ROUND(100.0 * (total_nilai - prior_month_value) / NULLIF(prior_month_value, 0), 2) AS mom_pct
FROM changes ORDER BY tahun, bulan;

\echo 'Q8: Ranking kategori berdasarkan volume ton'
WITH category_volume AS (
    SELECT p.category, SUM(f.qty_ton) AS qty_ton, SUM(f.total_nilai) AS total_nilai
    FROM fact_shipment f JOIN dim_product p ON p.product_key = f.product_key
    GROUP BY p.category
)
SELECT category, qty_ton, total_nilai,
       RANK() OVER (ORDER BY qty_ton DESC) AS volume_rank
FROM category_volume ORDER BY volume_rank;

\echo 'Q9: Akumulasi volume ton harian per tahun'
WITH daily AS (
    SELECT d.tanggal, d.tahun, SUM(f.qty_ton) AS qty_ton
    FROM fact_shipment f JOIN dim_date d ON d.date_key = f.shipment_date_key
    GROUP BY d.tanggal, d.tahun
)
SELECT tanggal, tahun, qty_ton,
       SUM(qty_ton) OVER (PARTITION BY tahun ORDER BY tanggal
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_qty_ton
FROM daily ORDER BY tanggal LIMIT 100;

\echo 'Q10: Produk teratas per negara tujuan dengan RANK'
WITH destination_product AS (
    SELECT d.destination_country, p.product_name, p.category,
           SUM(f.qty_ton) AS qty_ton, SUM(f.total_nilai) AS total_nilai
    FROM fact_shipment f
    JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
    JOIN dim_product p ON p.product_key = f.product_key
    GROUP BY d.destination_country, p.product_name, p.category
), ranked AS (
    SELECT *, RANK() OVER (PARTITION BY destination_country ORDER BY qty_ton DESC) AS product_rank
    FROM destination_product
)
SELECT destination_country, product_name, category, qty_ton, total_nilai, product_rank
FROM ranked WHERE product_rank <= 3 ORDER BY destination_country, product_rank;

\echo '10 QUERY ANALITIK SELESAI'
