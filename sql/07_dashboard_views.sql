-- =============================================================================
-- 07_dashboard_views.sql
-- VIEW read-only untuk dashboard Streamlit.
-- Idempotent: CREATE OR REPLACE VIEW.
-- Semua agregasi dilakukan di sini; Python hanya memformat dan memplot.
--
-- VIEW yang dibuat:
--   vw_kpi_total          — Total Revenue, Total Transaksi, AOV keseluruhan
--   vw_kpi_per_bulan      — KPI bulanan (untuk delta MoM)
--   vw_revenue_bulanan    — tren line chart
--   vw_revenue_kategori   — bar chart horizontal
--   vw_top_produk         — top-N produk (tabel + bar)
--   vw_revenue_saluran    — donut/bar kontribusi saluran
--   vw_heatmap_hari_bulan — heatmap transaksi hari x bulan
--   vw_revenue_kota       — bar kota
--   vw_metode_bayar       — distribusi metode pembayaran
--   vw_insight_data       — angka untuk panel Insight Bisnis
-- =============================================================================

-- ---------------------------------------------------------------------------
-- vw_kpi_total
-- Measure: Total Revenue, Total Transaksi, AOV, Total Qty
-- Dipakai: KPI cards (tanpa filter) + baseline verifikasi
-- DAX padanan: Total Revenue, Total Transaksi, AOV, Total Qty
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_kpi_total AS
SELECT
    SUM(fp.total_harga)                             AS total_revenue,
    COUNT(*)                                        AS total_transaksi,
    ROUND(AVG(fp.total_harga), 0)                   AS aov,
    SUM(fp.qty)                                     AS total_qty
FROM fact_penjualan fp;

-- ---------------------------------------------------------------------------
-- vw_kpi_per_bulan
-- Measure: Revenue dan transaksi per bulan/tahun, plus kolom LAG untuk delta MoM
-- Dipakai: KPI delta badge, line chart tren
-- DAX padanan: Revenue MoM %  (via LAG di SQL = DATEADD(-1,MONTH) di DAX)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_kpi_per_bulan AS
WITH bulanan AS (
    SELECT
        dt.tahun,
        dt.bulan,
        dt.nama_bulan,
        SUM(fp.total_harga)   AS revenue,
        COUNT(*)              AS transaksi,
        ROUND(AVG(fp.total_harga), 0) AS aov
    FROM fact_penjualan fp
    JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
    GROUP BY dt.tahun, dt.bulan, dt.nama_bulan
)
SELECT
    tahun,
    bulan,
    nama_bulan,
    revenue,
    transaksi,
    aov,
    LAG(revenue)    OVER (ORDER BY tahun, bulan) AS revenue_bulan_lalu,
    LAG(transaksi)  OVER (ORDER BY tahun, bulan) AS transaksi_bulan_lalu,
    CASE
        WHEN LAG(revenue) OVER (ORDER BY tahun, bulan) IS NULL
          OR LAG(revenue) OVER (ORDER BY tahun, bulan) = 0
        THEN NULL
        ELSE ROUND(
            (revenue - LAG(revenue) OVER (ORDER BY tahun, bulan)) * 100.0
            / LAG(revenue) OVER (ORDER BY tahun, bulan),
        2)
    END AS mom_pct
FROM bulanan
ORDER BY tahun, bulan;

-- ---------------------------------------------------------------------------
-- vw_revenue_bulanan
-- Measure: Revenue dan transaksi per tanggal (grain harian) untuk line/area chart
-- Dipakai: Grafik 1 — tren revenue bulanan (agregat ke bulan di Python)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_revenue_bulanan AS
SELECT
    dt.tahun,
    dt.bulan,
    dt.nama_bulan,
    dt.kuartal,
    SUM(fp.total_harga)                   AS revenue,
    COUNT(*)                              AS transaksi,
    ROUND(AVG(fp.total_harga), 0)         AS aov,
    SUM(fp.qty)                           AS qty
FROM fact_penjualan fp
JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
GROUP BY dt.tahun, dt.bulan, dt.nama_bulan, dt.kuartal
ORDER BY dt.tahun, dt.bulan;

-- ---------------------------------------------------------------------------
-- vw_revenue_kategori
-- Measure: Revenue, transaksi, qty per kategori produk
-- Dipakai: Grafik 2 — bar horizontal kategori
-- DAX padanan: Total Revenue di-slice oleh dim_produk[kategori]
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_revenue_kategori AS
SELECT
    dp.kategori,
    SUM(fp.total_harga)                   AS revenue,
    COUNT(*)                              AS transaksi,
    SUM(fp.qty)                           AS qty,
    ROUND(AVG(fp.harga_satuan), 0)        AS avg_harga
FROM fact_penjualan fp
JOIN dim_produk dp ON dp.produk_key = fp.produk_key
GROUP BY dp.kategori
ORDER BY revenue DESC;

-- ---------------------------------------------------------------------------
-- vw_top_produk
-- Measure: Revenue, transaksi, qty per produk (semua; Python ambil top-N)
-- Dipakai: Grafik 3 — tabel top-N + bar chart
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_top_produk AS
SELECT
    dp.nama_produk,
    dp.kategori,
    SUM(fp.total_harga)             AS revenue,
    COUNT(*)                        AS transaksi,
    SUM(fp.qty)                     AS qty,
    ROUND(AVG(fp.harga_satuan), 0)  AS avg_harga,
    RANK() OVER (ORDER BY SUM(fp.total_harga) DESC) AS rank_revenue
FROM fact_penjualan fp
JOIN dim_produk dp ON dp.produk_key = fp.produk_key
GROUP BY dp.nama_produk, dp.kategori
ORDER BY revenue DESC;

-- ---------------------------------------------------------------------------
-- vw_revenue_saluran
-- Measure: Revenue dan % share per saluran penjualan
-- Dipakai: Grafik 4 — donut chart kontribusi saluran
-- DAX padanan: Revenue % dari Total di-slice oleh dim_saluran[saluran]
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_revenue_saluran AS
SELECT
    ds.saluran,
    SUM(fp.total_harga)                                       AS revenue,
    COUNT(*)                                                  AS transaksi,
    ROUND(
        SUM(fp.total_harga) * 100.0 / SUM(SUM(fp.total_harga)) OVER (),
    2)                                                        AS pct_revenue
FROM fact_penjualan fp
JOIN dim_saluran ds ON ds.saluran_key = fp.saluran_key
GROUP BY ds.saluran
ORDER BY revenue DESC;

-- ---------------------------------------------------------------------------
-- vw_heatmap_hari_bulan
-- Measure: Jumlah transaksi per (nama_hari, bulan) — untuk heatmap
-- Dipakai: Grafik 5 — heatmap hari x bulan
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_heatmap_hari_bulan AS
SELECT
    dt.nama_hari,
    dt.bulan,
    dt.nama_bulan,
    dt.tahun,
    COUNT(*)                AS transaksi,
    SUM(fp.total_harga)     AS revenue
FROM fact_penjualan fp
JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
GROUP BY dt.nama_hari, dt.bulan, dt.nama_bulan, dt.tahun
ORDER BY dt.bulan, dt.nama_hari;

-- ---------------------------------------------------------------------------
-- vw_revenue_kota
-- Measure: Revenue dan transaksi per kota pelanggan
-- Dipakai: Grafik 6 — bar kota (bonus visual)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_revenue_kota AS
SELECT
    dpl.kota,
    SUM(fp.total_harga)             AS revenue,
    COUNT(*)                        AS transaksi,
    ROUND(AVG(fp.total_harga), 0)   AS aov
FROM fact_penjualan fp
JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
GROUP BY dpl.kota
ORDER BY revenue DESC;

-- ---------------------------------------------------------------------------
-- vw_metode_bayar
-- Measure: Transaksi dan revenue per metode bayar x saluran
-- Dipakai: tabel detail metode pembayaran
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_metode_bayar AS
SELECT
    ds.saluran,
    ds.metode_bayar,
    COUNT(*)                AS transaksi,
    SUM(fp.total_harga)     AS revenue
FROM fact_penjualan fp
JOIN dim_saluran ds ON ds.saluran_key = fp.saluran_key
GROUP BY ds.saluran, ds.metode_bayar
ORDER BY ds.saluran, revenue DESC;

-- ---------------------------------------------------------------------------
-- vw_insight_data
-- Angka untuk panel Insight Bisnis — satu baris per insight
-- Dipakai: Panel "Insight Bisnis" (angka dihitung di SQL, bukan hardcode)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_insight_data AS
WITH
kategori_rank AS (
    SELECT dp.kategori, SUM(fp.total_harga) AS rev
    FROM fact_penjualan fp
    JOIN dim_produk dp ON dp.produk_key = fp.produk_key
    GROUP BY dp.kategori
    ORDER BY rev DESC LIMIT 1
),
produk_rank AS (
    SELECT dp.nama_produk, dp.kategori, SUM(fp.total_harga) AS rev
    FROM fact_penjualan fp
    JOIN dim_produk dp ON dp.produk_key = fp.produk_key
    GROUP BY dp.nama_produk, dp.kategori
    ORDER BY rev DESC LIMIT 1
),
kota_dominan AS (
    SELECT dpl.kota, SUM(fp.total_harga) AS rev,
           ROUND(SUM(fp.total_harga)*100.0 / SUM(SUM(fp.total_harga)) OVER(), 1) AS pct
    FROM fact_penjualan fp
    JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
    GROUP BY dpl.kota ORDER BY rev DESC LIMIT 1
),
bulan_terbaik AS (
    SELECT dt.tahun, dt.bulan, dt.nama_bulan, SUM(fp.total_harga) AS rev
    FROM fact_penjualan fp
    JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
    GROUP BY dt.tahun, dt.bulan, dt.nama_bulan
    ORDER BY rev DESC LIMIT 1
),
saluran_rank AS (
    SELECT ds.saluran, COUNT(*) AS trx,
           ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER(), 1) AS pct
    FROM fact_penjualan fp
    JOIN dim_saluran ds ON ds.saluran_key = fp.saluran_key
    GROUP BY ds.saluran ORDER BY trx DESC LIMIT 1
),
rev_per_tahun AS (
    SELECT dt.tahun, SUM(fp.total_harga) AS rev
    FROM fact_penjualan fp
    JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
    GROUP BY dt.tahun
)
SELECT
    (SELECT kategori FROM kategori_rank)                    AS top_kategori,
    (SELECT rev      FROM kategori_rank)                    AS top_kategori_rev,
    (SELECT nama_produk FROM produk_rank)                   AS top_produk,
    (SELECT rev      FROM produk_rank)                      AS top_produk_rev,
    (SELECT kota     FROM kota_dominan)                     AS kota_dominan,
    (SELECT rev      FROM kota_dominan)                     AS kota_dominan_rev,
    (SELECT pct      FROM kota_dominan)                     AS kota_dominan_pct,
    (SELECT tahun    FROM bulan_terbaik)                    AS bulan_terbaik_tahun,
    (SELECT nama_bulan FROM bulan_terbaik)                  AS bulan_terbaik_nama,
    (SELECT rev      FROM bulan_terbaik)                    AS bulan_terbaik_rev,
    (SELECT saluran  FROM saluran_rank)                     AS top_saluran,
    (SELECT pct      FROM saluran_rank)                     AS top_saluran_pct,
    (SELECT rev FROM rev_per_tahun WHERE tahun = 2023)      AS rev_2023,
    (SELECT rev FROM rev_per_tahun WHERE tahun = 2024)      AS rev_2024,
    ROUND(
        ((SELECT rev FROM rev_per_tahun WHERE tahun = 2024) -
         (SELECT rev FROM rev_per_tahun WHERE tahun = 2023)) * 100.0
        / NULLIF((SELECT rev FROM rev_per_tahun WHERE tahun = 2023), 0),
    1)                                                      AS yoy_pct;
