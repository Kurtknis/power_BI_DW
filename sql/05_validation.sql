\echo 'MSC WAREHOUSE VALIDATION'

-- V1: memastikan setiap baris clean_data menjadi tepat satu baris fakta.
SELECT
    (SELECT COUNT(*) FROM clean_data) AS clean_rows,
    (SELECT COUNT(*) FROM fact_shipment) AS fact_rows,
    (SELECT COUNT(*) FROM clean_data) = (SELECT COUNT(*) FROM fact_shipment) AS passed;

-- V2: memastikan tidak ada shipment_id ganda di fakta.
SELECT COUNT(*) AS duplicate_shipment_ids,
       COUNT(*) = 0 AS passed
FROM (
    SELECT shipment_id FROM fact_shipment
    GROUP BY shipment_id HAVING COUNT(*) > 1
) AS duplicates;

-- V3: seluruh FK termasuk role-playing tanggal harus punya pasangan dimensi.
SELECT COUNT(*) AS orphan_foreign_keys,
       COUNT(*) = 0 AS passed
FROM (
    SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_date d ON d.date_key = f.shipment_date_key WHERE d.date_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_date d ON d.date_key = f.etd_key WHERE d.date_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_date d ON d.date_key = f.eta_key WHERE d.date_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_date d ON d.date_key = f.docking_date_key WHERE d.date_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_customer d ON d.customer_key = f.customer_key WHERE d.customer_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_product d ON d.product_key = f.product_key WHERE d.product_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_vessel d ON d.vessel_key = f.vessel_key WHERE d.vessel_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_origin_port d ON d.origin_port_key = f.origin_port_key WHERE d.origin_port_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key WHERE d.destination_port_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_status d ON d.status_key = f.status_key WHERE d.status_key IS NULL
    UNION ALL SELECT f.fact_shipment_key FROM fact_shipment f LEFT JOIN dim_packaging d ON d.packaging_key = f.packaging_key WHERE d.packaging_key IS NULL
) AS orphans;

-- V4: total_nilai fakta harus sama dengan total clean_data.
SELECT
    (SELECT COALESCE(SUM(total_nilai), 0) FROM clean_data) AS clean_total_nilai,
    (SELECT COALESCE(SUM(total_nilai), 0) FROM fact_shipment) AS fact_total_nilai,
    (SELECT COALESCE(SUM(total_nilai), 0) FROM clean_data) =
        (SELECT COALESCE(SUM(total_nilai), 0) FROM fact_shipment) AS passed;

-- V5: total volume ton fakta harus sama dengan clean_data.
SELECT
    (SELECT COALESCE(SUM(qty_ton), 0) FROM clean_data) AS clean_qty_ton,
    (SELECT COALESCE(SUM(qty_ton), 0) FROM fact_shipment) AS fact_qty_ton,
    (SELECT COALESCE(SUM(qty_ton), 0) FROM clean_data) =
        (SELECT COALESCE(SUM(qty_ton), 0) FROM fact_shipment) AS passed;

-- V6: tidak ada FK NULL, termasuk docking yang memakai anggota tanggal tidak diketahui.
SELECT COUNT(*) AS null_foreign_keys,
       COUNT(*) = 0 AS passed
FROM fact_shipment
WHERE shipment_date_key IS NULL OR etd_key IS NULL OR eta_key IS NULL OR docking_date_key IS NULL
   OR customer_key IS NULL OR product_key IS NULL OR vessel_key IS NULL
   OR origin_port_key IS NULL OR destination_port_key IS NULL
   OR status_key IS NULL OR packaging_key IS NULL;

-- V7: measure dan unit ternormalisasi mematuhi aturan ETL.
SELECT COUNT(*) AS invalid_measures,
       COUNT(*) = 0 AS passed
FROM fact_shipment
WHERE qty_asli <= 0 OR qty_ton <= 0 OR unit_price <= 0
   OR total_nilai <> ROUND(qty_asli * unit_price, 2)
   OR NOT ((unit = 'kg' AND qty_ton = qty_asli / 1000)
        OR (unit = 'ton' AND qty_ton = qty_asli));

-- V8: tampilkan rentang tanggal bisnis dan ukuran kalender untuk pemeriksaan.
SELECT MIN(shipment_date) AS min_shipment_date,
       MAX(shipment_date) AS max_shipment_date,
       (SELECT COUNT(*) FROM dim_date WHERE date_key <> 0) AS calendar_days
FROM clean_data;

-- V9: catat jumlah baris seluruh tabel warehouse untuk kamus data.
SELECT 'clean_data' AS table_name, COUNT(*) AS row_count FROM clean_data
UNION ALL SELECT 'fact_shipment', COUNT(*) FROM fact_shipment
UNION ALL SELECT 'dim_date', COUNT(*) FROM dim_date
UNION ALL SELECT 'dim_customer', COUNT(*) FROM dim_customer
UNION ALL SELECT 'dim_product', COUNT(*) FROM dim_product
UNION ALL SELECT 'dim_vessel', COUNT(*) FROM dim_vessel
UNION ALL SELECT 'dim_origin_port', COUNT(*) FROM dim_origin_port
UNION ALL SELECT 'dim_destination_port', COUNT(*) FROM dim_destination_port
UNION ALL SELECT 'dim_status', COUNT(*) FROM dim_status
UNION ALL SELECT 'dim_packaging', COUNT(*) FROM dim_packaging
ORDER BY table_name;

-- V10: catat kardinalitas label kanonik yang dipakai dashboard.
SELECT 'category' AS attribute_name, COUNT(DISTINCT category) AS value_count FROM clean_data
UNION ALL SELECT 'unit', COUNT(DISTINCT unit) FROM clean_data
UNION ALL SELECT 'origin_port', COUNT(DISTINCT origin_port) FROM clean_data
UNION ALL SELECT 'destination_country', COUNT(DISTINCT destination_country) FROM clean_data
UNION ALL SELECT 'status', COUNT(DISTINCT status) FROM clean_data
UNION ALL SELECT 'vessel', COUNT(DISTINCT vessel_id) FROM clean_data
ORDER BY attribute_name;

-- V11: catat jenis constraint pada fakta.
SELECT contype AS constraint_type, COUNT(*) AS constraint_count
FROM pg_constraint
WHERE conrelid = 'fact_shipment'::regclass
GROUP BY contype
ORDER BY contype;
