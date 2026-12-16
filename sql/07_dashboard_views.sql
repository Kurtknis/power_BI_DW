-- Read-only SQL interface untuk dashboard Streamlit.

CREATE OR REPLACE VIEW vw_shipment_detail AS
SELECT
    f.shipment_id,
    shipment_date.tanggal AS shipment_date,
    shipment_date.tahun,
    shipment_date.bulan,
    shipment_date.nama_bulan,
    shipment_date.kuartal,
    shipment_date.nama_hari,
    etd.tanggal AS etd,
    eta.tanggal AS eta,
    docking.tanggal AS docking_date,
    c.customer_id,
    c.customer_name,
    f.customer_type,
    f.membership_status,
    p.product_id,
    p.product_name,
    p.category,
    packaging.packaging,
    f.qty_asli,
    f.unit_asli,
    f.unit,
    f.qty_ton,
    f.unit_price,
    f.total_nilai,
    v.vessel_id,
    v.vessel_name,
    v.shipping_line,
    origin.origin_port,
    origin.origin_city,
    destination.destination_port,
    destination.destination_country,
    s.status,
    f.lead_time_hari,
    f.delay_hari,
    f.is_ontime
FROM fact_shipment f
JOIN dim_date shipment_date ON shipment_date.date_key = f.shipment_date_key
JOIN dim_date etd ON etd.date_key = f.etd_key
JOIN dim_date eta ON eta.date_key = f.eta_key
JOIN dim_date docking ON docking.date_key = f.docking_date_key
JOIN dim_customer c ON c.customer_key = f.customer_key
JOIN dim_product p ON p.product_key = f.product_key
JOIN dim_vessel v ON v.vessel_key = f.vessel_key
JOIN dim_origin_port origin ON origin.origin_port_key = f.origin_port_key
JOIN dim_destination_port destination ON destination.destination_port_key = f.destination_port_key
JOIN dim_status s ON s.status_key = f.status_key
JOIN dim_packaging packaging ON packaging.packaging_key = f.packaging_key;

CREATE OR REPLACE VIEW vw_kpi_total AS
SELECT COUNT(*) AS shipment_count,
       COALESCE(SUM(qty_ton), 0) AS total_qty_ton,
       COALESCE(SUM(total_nilai), 0) AS total_nilai_indikatif,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_ontime IS TRUE) /
             NULLIF(COUNT(*) FILTER (WHERE is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct,
       ROUND(AVG(delay_hari) FILTER (WHERE delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment;

CREATE OR REPLACE VIEW vw_monthly_trend AS
SELECT d.tahun, d.bulan, d.nama_bulan, d.kuartal,
       COUNT(*) AS shipment_count, SUM(f.qty_ton) AS qty_ton,
       SUM(f.total_nilai) AS total_nilai_indikatif,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment f JOIN dim_date d ON d.date_key = f.shipment_date_key
GROUP BY d.tahun, d.bulan, d.nama_bulan, d.kuartal;

CREATE OR REPLACE VIEW vw_destination_summary AS
SELECT d.destination_country, d.destination_port,
       COUNT(*) AS shipment_count, SUM(f.qty_ton) AS qty_ton,
       SUM(f.total_nilai) AS total_nilai_indikatif,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment f JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
GROUP BY d.destination_country, d.destination_port;

CREATE OR REPLACE VIEW vw_product_summary AS
SELECT p.category, p.product_name, COUNT(*) AS shipment_count,
       SUM(f.qty_ton) AS qty_ton, SUM(f.total_nilai) AS total_nilai_indikatif
FROM fact_shipment f JOIN dim_product p ON p.product_key = f.product_key
GROUP BY p.category, p.product_name;

CREATE OR REPLACE VIEW vw_status_summary AS
SELECT s.status, COUNT(*) AS shipment_count,
       COUNT(*) FILTER (WHERE f.is_ontime IS TRUE) AS ontime_count,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days
FROM fact_shipment f JOIN dim_status s ON s.status_key = f.status_key
GROUP BY s.status;

CREATE OR REPLACE VIEW vw_vessel_performance AS
SELECT v.vessel_name, v.shipping_line, COUNT(*) AS shipment_count,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_ontime IS TRUE) /
             NULLIF(COUNT(*) FILTER (WHERE f.is_ontime IS NOT NULL), 0), 2) AS ontime_rate_pct
FROM fact_shipment f JOIN dim_vessel v ON v.vessel_key = f.vessel_key
GROUP BY v.vessel_name, v.shipping_line;

CREATE OR REPLACE VIEW vw_route_performance AS
SELECT o.origin_port, o.origin_city, d.destination_port, d.destination_country,
       COUNT(*) AS shipment_count,
       ROUND(AVG(f.delay_hari) FILTER (WHERE f.delay_hari IS NOT NULL), 2) AS avg_delay_days,
       SUM(f.qty_ton) AS qty_ton
FROM fact_shipment f
JOIN dim_origin_port o ON o.origin_port_key = f.origin_port_key
JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
GROUP BY o.origin_port, o.origin_city, d.destination_port, d.destination_country;

CREATE OR REPLACE VIEW vw_insight_data AS
WITH country_rank AS (
    SELECT d.destination_country, SUM(f.total_nilai) AS total_nilai,
           SUM(f.qty_ton) AS qty_ton
    FROM fact_shipment f JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
    GROUP BY d.destination_country ORDER BY qty_ton DESC LIMIT 1
), category_rank AS (
    SELECT p.category, SUM(f.qty_ton) AS qty_ton
    FROM fact_shipment f JOIN dim_product p ON p.product_key = f.product_key
    GROUP BY p.category ORDER BY qty_ton DESC LIMIT 1
), route_rank AS (
    SELECT o.origin_port, d.destination_port, AVG(f.delay_hari) AS avg_delay_days
    FROM fact_shipment f
    JOIN dim_origin_port o ON o.origin_port_key = f.origin_port_key
    JOIN dim_destination_port d ON d.destination_port_key = f.destination_port_key
    WHERE f.delay_hari IS NOT NULL
    GROUP BY o.origin_port, d.destination_port HAVING COUNT(*) >= 2
    ORDER BY avg_delay_days DESC LIMIT 1
), vessel_rank AS (
    SELECT v.vessel_name, AVG(f.delay_hari) AS avg_delay_days
    FROM fact_shipment f JOIN dim_vessel v ON v.vessel_key = f.vessel_key
    WHERE f.delay_hari IS NOT NULL
    GROUP BY v.vessel_name ORDER BY avg_delay_days DESC LIMIT 1
)
SELECT
    (SELECT destination_country FROM country_rank) AS top_destination_country,
    (SELECT total_nilai FROM country_rank) AS top_destination_value,
    (SELECT qty_ton FROM country_rank) AS top_destination_qty_ton,
    (SELECT category FROM category_rank) AS top_category,
    (SELECT qty_ton FROM category_rank) AS top_category_qty_ton,
    (SELECT origin_port FROM route_rank) AS worst_route_origin,
    (SELECT destination_port FROM route_rank) AS worst_route_destination,
    (SELECT avg_delay_days FROM route_rank) AS worst_route_avg_delay_days,
    (SELECT vessel_name FROM vessel_rank) AS worst_vessel,
    (SELECT avg_delay_days FROM vessel_rank) AS worst_vessel_avg_delay_days,
    (SELECT ontime_rate_pct FROM vw_kpi_total) AS ontime_rate_pct,
    (SELECT avg_delay_days FROM vw_kpi_total) AS avg_delay_days;
