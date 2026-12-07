-- =============================================================================
-- 05_validation.sql
-- Validasi integritas warehouse setelah proses load.
-- Semua query harus mengembalikan 0 pada kolom "pelanggaran".
-- =============================================================================

\echo ''
\echo '=== VALIDASI WAREHOUSE ==='
\echo ''

-- ---------------------------------------------------------------------------
-- V1: Row count fact = row count clean_data
-- ---------------------------------------------------------------------------
\echo 'V1: Row count fact_penjualan vs clean_data (harus sama)'
SELECT
    (SELECT COUNT(*) FROM clean_data)      AS baris_clean_data,
    (SELECT COUNT(*) FROM fact_penjualan)  AS baris_fact,
    ABS(
        (SELECT COUNT(*) FROM clean_data) -
        (SELECT COUNT(*) FROM fact_penjualan)
    )                                      AS selisih;

-- ---------------------------------------------------------------------------
-- V2: Orphan FK — fact tanpa pasangan di dim_tanggal
-- ---------------------------------------------------------------------------
\echo 'V2: Orphan FK ke dim_tanggal (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan f
WHERE  NOT EXISTS (
    SELECT 1 FROM dim_tanggal dt WHERE dt.tanggal_key = f.tanggal_key
);

-- ---------------------------------------------------------------------------
-- V3: Orphan FK — fact tanpa pasangan di dim_produk
-- ---------------------------------------------------------------------------
\echo 'V3: Orphan FK ke dim_produk (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan f
WHERE  NOT EXISTS (
    SELECT 1 FROM dim_produk dp WHERE dp.produk_key = f.produk_key
);

-- ---------------------------------------------------------------------------
-- V4: Orphan FK — fact tanpa pasangan di dim_pelanggan
-- ---------------------------------------------------------------------------
\echo 'V4: Orphan FK ke dim_pelanggan (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan f
WHERE  NOT EXISTS (
    SELECT 1 FROM dim_pelanggan dpl WHERE dpl.pelanggan_key = f.pelanggan_key
);

-- ---------------------------------------------------------------------------
-- V5: Orphan FK — fact tanpa pasangan di dim_saluran
-- ---------------------------------------------------------------------------
\echo 'V5: Orphan FK ke dim_saluran (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan f
WHERE  NOT EXISTS (
    SELECT 1 FROM dim_saluran ds WHERE ds.saluran_key = f.saluran_key
);

-- ---------------------------------------------------------------------------
-- V6: total_harga mismatch di fact
-- ---------------------------------------------------------------------------
\echo 'V6: Mismatch total_harga di fact (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan
WHERE  total_harga != harga_satuan * qty;

-- ---------------------------------------------------------------------------
-- V7: SUM total_harga harus cocok antara clean_data dan fact
-- ---------------------------------------------------------------------------
\echo 'V7: SUM total_harga clean_data vs fact (selisih harus 0)'
SELECT
    (SELECT SUM(total_harga) FROM clean_data)     AS sum_clean,
    (SELECT SUM(total_harga) FROM fact_penjualan) AS sum_fact,
    ABS(
        (SELECT SUM(total_harga) FROM clean_data) -
        (SELECT SUM(total_harga) FROM fact_penjualan)
    )                                              AS selisih;

-- ---------------------------------------------------------------------------
-- V8: Duplikat transaction_id di fact
-- ---------------------------------------------------------------------------
\echo 'V8: Duplikat transaction_id di fact (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM (
    SELECT transaction_id
    FROM   fact_penjualan
    GROUP  BY transaction_id
    HAVING COUNT(*) > 1
) sub;

-- ---------------------------------------------------------------------------
-- V9: Tanggal di fact di luar dimensi kalender
-- ---------------------------------------------------------------------------
\echo 'V9: tanggal_key di fact tidak ada di dim_tanggal (harus 0)'
SELECT COUNT(*) AS pelanggaran
FROM   fact_penjualan
WHERE  tanggal_key NOT IN (SELECT tanggal_key FROM dim_tanggal);

-- ---------------------------------------------------------------------------
-- Ringkasan ukuran tabel
-- ---------------------------------------------------------------------------
\echo ''
\echo '--- Ukuran tabel ---'
SELECT
    relname                                   AS tabel,
    n_live_tup                                AS estimasi_baris
FROM   pg_stat_user_tables
WHERE  relname IN (
    'clean_data','dim_tanggal','dim_produk',
    'dim_pelanggan','dim_saluran','fact_penjualan'
)
ORDER  BY relname;

\echo ''
\echo '=== VALIDASI SELESAI ==='
