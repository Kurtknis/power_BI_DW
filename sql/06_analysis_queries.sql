-- =============================================================================
-- 06_analysis_queries.sql
-- Query analitik terhadap warehouse Toko Maju.
-- Mencakup: JOIN multi-tabel, GROUP BY, HAVING, CTE, window function
--           (ranking dan running total).
-- Jalankan: psql ... -f sql/06_analysis_queries.sql | tee logs/sql_analysis.log
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Q1: Total revenue dan jumlah transaksi per bulan per tahun
--     Teknik: JOIN fact ↔ dim_tanggal, GROUP BY, ORDER BY
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q1: Revenue dan jumlah transaksi per bulan'

SELECT
    dt.tahun,
    dt.bulan,
    dt.nama_bulan,
    COUNT(*)                        AS jumlah_transaksi,
    SUM(fp.total_harga)             AS total_revenue,
    ROUND(AVG(fp.total_harga), 0)   AS aov
FROM fact_penjualan fp
JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
GROUP BY dt.tahun, dt.bulan, dt.nama_bulan
ORDER BY dt.tahun, dt.bulan;

-- ---------------------------------------------------------------------------
-- Q2: Revenue per kategori produk, urutkan tertinggi ke terendah
--     Teknik: JOIN fact ↔ dim_produk, GROUP BY, ORDER BY
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q2: Revenue per kategori produk'

SELECT
    dp.kategori,
    COUNT(*)                        AS jumlah_transaksi,
    SUM(fp.qty)                     AS total_qty,
    SUM(fp.total_harga)             AS total_revenue,
    ROUND(AVG(fp.harga_satuan), 0)  AS avg_harga_satuan
FROM fact_penjualan fp
JOIN dim_produk dp ON dp.produk_key = fp.produk_key
GROUP BY dp.kategori
ORDER BY total_revenue DESC;

-- ---------------------------------------------------------------------------
-- Q3: Top-10 produk berdasarkan revenue
--     Teknik: JOIN, GROUP BY, ORDER BY, LIMIT
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q3: Top-10 produk berdasarkan revenue'

SELECT
    dp.nama_produk,
    dp.kategori,
    COUNT(*)                AS jumlah_transaksi,
    SUM(fp.qty)             AS total_qty,
    SUM(fp.total_harga)     AS total_revenue
FROM fact_penjualan fp
JOIN dim_produk dp ON dp.produk_key = fp.produk_key
GROUP BY dp.nama_produk, dp.kategori
ORDER BY total_revenue DESC
LIMIT 10;

-- ---------------------------------------------------------------------------
-- Q4: Kota dengan revenue di atas rata-rata (HAVING + subquery)
--     Teknik: JOIN, GROUP BY, HAVING
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q4: Kota dengan revenue di atas rata-rata'

SELECT
    dpl.kota,
    COUNT(*)                AS jumlah_transaksi,
    SUM(fp.total_harga)     AS total_revenue
FROM fact_penjualan fp
JOIN dim_pelanggan dpl ON dpl.pelanggan_key = fp.pelanggan_key
GROUP BY dpl.kota
HAVING SUM(fp.total_harga) > (
    SELECT AVG(rev)
    FROM (
        SELECT SUM(total_harga) AS rev
        FROM fact_penjualan fp2
        JOIN dim_pelanggan dpl2 ON dpl2.pelanggan_key = fp2.pelanggan_key
        GROUP BY dpl2.kota
    ) sub
)
ORDER BY total_revenue DESC;

-- ---------------------------------------------------------------------------
-- Q5: Perbandingan revenue antar saluran penjualan per tahun
--     Teknik: JOIN, GROUP BY dua dimensi, ORDER BY
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q5: Revenue per saluran per tahun'

SELECT
    dt.tahun,
    ds.saluran,
    COUNT(*)                AS jumlah_transaksi,
    SUM(fp.total_harga)     AS total_revenue,
    ROUND(
        SUM(fp.total_harga) * 100.0 /
        SUM(SUM(fp.total_harga)) OVER (PARTITION BY dt.tahun),
    2)                      AS pct_dari_tahun
FROM fact_penjualan fp
JOIN dim_tanggal  dt ON dt.tanggal_key   = fp.tanggal_key
JOIN dim_saluran  ds ON ds.saluran_key   = fp.saluran_key
GROUP BY dt.tahun, ds.saluran
ORDER BY dt.tahun, total_revenue DESC;

-- ---------------------------------------------------------------------------
-- Q6: CTE — revenue bulanan 2023 vs 2024, hitung growth MoM %
--     Teknik: CTE, LAG window function, aritmatika persen
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q6: Revenue bulanan dengan growth MoM % (CTE + LAG)'

WITH bulanan AS (
    SELECT
        dt.tahun,
        dt.bulan,
        dt.nama_bulan,
        SUM(fp.total_harga) AS revenue
    FROM fact_penjualan fp
    JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
    GROUP BY dt.tahun, dt.bulan, dt.nama_bulan
),
dengan_prev AS (
    SELECT
        tahun,
        bulan,
        nama_bulan,
        revenue,
        LAG(revenue) OVER (ORDER BY tahun, bulan) AS revenue_bulan_lalu
    FROM bulanan
)
SELECT
    tahun,
    bulan,
    nama_bulan,
    revenue,
    revenue_bulan_lalu,
    CASE
        WHEN revenue_bulan_lalu IS NULL OR revenue_bulan_lalu = 0 THEN NULL
        ELSE ROUND(
            (revenue - revenue_bulan_lalu) * 100.0 / revenue_bulan_lalu, 2
        )
    END AS growth_mom_pct
FROM dengan_prev
ORDER BY tahun, bulan;

-- ---------------------------------------------------------------------------
-- Q7: Ranking produk dalam setiap kategori berdasarkan revenue
--     Teknik: RANK() window function PARTITION BY kategori
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q7: Ranking produk dalam kategori (RANK window function)'

WITH produk_revenue AS (
    SELECT
        dp.kategori,
        dp.nama_produk,
        SUM(fp.total_harga)   AS total_revenue,
        SUM(fp.qty)           AS total_qty
    FROM fact_penjualan fp
    JOIN dim_produk dp ON dp.produk_key = fp.produk_key
    GROUP BY dp.kategori, dp.nama_produk
)
SELECT
    kategori,
    nama_produk,
    total_revenue,
    total_qty,
    RANK() OVER (
        PARTITION BY kategori
        ORDER BY total_revenue DESC
    ) AS rank_dalam_kategori
FROM produk_revenue
ORDER BY kategori, rank_dalam_kategori;

-- ---------------------------------------------------------------------------
-- Q8: Running total revenue harian (kumulatif) per tahun
--     Teknik: SUM() OVER (ORDER BY tanggal) — running total window function
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q8: Running total revenue harian kumulatif'

WITH harian AS (
    SELECT
        dt.tanggal,
        dt.tahun,
        dt.nama_bulan,
        SUM(fp.total_harga) AS revenue_hari_ini
    FROM fact_penjualan fp
    JOIN dim_tanggal dt ON dt.tanggal_key = fp.tanggal_key
    GROUP BY dt.tanggal, dt.tahun, dt.nama_bulan
)
SELECT
    tanggal,
    tahun,
    nama_bulan,
    revenue_hari_ini,
    SUM(revenue_hari_ini) OVER (
        PARTITION BY tahun
        ORDER BY tanggal
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total_ytd
FROM harian
ORDER BY tanggal
LIMIT 60;   -- tampilkan 60 baris pertama; hapus LIMIT untuk hasil lengkap

-- ---------------------------------------------------------------------------
-- Q9: Metode pembayaran paling populer per saluran (CTE + RANK)
--     Teknik: CTE, RANK PARTITION BY
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q9: Metode pembayaran terpopuler per saluran (CTE + RANK)'

WITH transaksi_per_metode AS (
    SELECT
        ds.saluran,
        ds.metode_bayar,
        COUNT(*)            AS jumlah_transaksi,
        SUM(fp.total_harga) AS total_revenue
    FROM fact_penjualan fp
    JOIN dim_saluran ds ON ds.saluran_key = fp.saluran_key
    GROUP BY ds.saluran, ds.metode_bayar
),
ranked AS (
    SELECT
        saluran,
        metode_bayar,
        jumlah_transaksi,
        total_revenue,
        RANK() OVER (
            PARTITION BY saluran
            ORDER BY jumlah_transaksi DESC
        ) AS rank_metode
    FROM transaksi_per_metode
)
SELECT *
FROM ranked
ORDER BY saluran, rank_metode;

-- ---------------------------------------------------------------------------
-- Q10: Produk dengan qty terjual > rata-rata qty per kategori
--      Teknik: CTE, HAVING, AVG per grup
-- ---------------------------------------------------------------------------
\echo ''
\echo 'Q10: Produk dengan qty di atas rata-rata kategorinya'

WITH qty_per_produk AS (
    SELECT
        dp.kategori,
        dp.nama_produk,
        SUM(fp.qty)         AS total_qty,
        SUM(fp.total_harga) AS total_revenue
    FROM fact_penjualan fp
    JOIN dim_produk dp ON dp.produk_key = fp.produk_key
    GROUP BY dp.kategori, dp.nama_produk
),
avg_per_kategori AS (
    SELECT
        kategori,
        AVG(total_qty) AS avg_qty_kategori
    FROM qty_per_produk
    GROUP BY kategori
)
SELECT
    q.kategori,
    q.nama_produk,
    q.total_qty,
    ROUND(a.avg_qty_kategori, 1) AS avg_qty_kategori,
    q.total_revenue
FROM qty_per_produk q
JOIN avg_per_kategori a ON a.kategori = q.kategori
WHERE q.total_qty > a.avg_qty_kategori
ORDER BY q.kategori, q.total_qty DESC;

\echo ''
\echo '=== 10 QUERY ANALITIK SELESAI ==='
