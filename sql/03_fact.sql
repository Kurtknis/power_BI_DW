-- =============================================================================
-- 03_fact.sql
-- Membuat dan mengisi tabel fakta: fact_penjualan
--
-- GRAIN: satu baris = satu baris transaksi dari clean_data
--        (satu item produk dalam satu transaksi pada satu tanggal).
--        Jika satu struk memuat banyak produk, tiap produk = satu baris.
--
-- FK ke:
--   dim_tanggal   via tanggal_key (YYYYMMDD)
--   dim_produk    via produk_key
--   dim_pelanggan via pelanggan_key
--   dim_saluran   via saluran_key
--
-- Measure yang disimpan:
--   harga_satuan, qty, total_harga (= harga_satuan * qty)
-- =============================================================================

DROP TABLE IF EXISTS fact_penjualan CASCADE;

CREATE TABLE fact_penjualan (
    penjualan_key   SERIAL          PRIMARY KEY,

    -- Foreign keys ke dimensi
    tanggal_key     INTEGER         NOT NULL,
    produk_key      INTEGER         NOT NULL,
    pelanggan_key   INTEGER         NOT NULL,
    saluran_key     INTEGER         NOT NULL,

    -- Degenerate dimension (business key langsung di fakta, tidak butuh tabel sendiri)
    transaction_id  VARCHAR(10)     NOT NULL,

    -- Measure
    harga_satuan    INTEGER         NOT NULL,
    qty             SMALLINT        NOT NULL,
    total_harga     INTEGER         NOT NULL   -- = harga_satuan * qty, sudah divalidasi
);

COMMENT ON TABLE fact_penjualan IS
    'Tabel fakta penjualan Toko Maju. '
    'Grain: satu item produk per transaksi per tanggal. '
    'Measure: harga_satuan, qty, total_harga.';

-- Isi fact_penjualan dengan lookup FK ke tiap dimensi
INSERT INTO fact_penjualan
    (tanggal_key, produk_key, pelanggan_key, saluran_key,
     transaction_id, harga_satuan, qty, total_harga)
SELECT
    TO_CHAR(c.tanggal, 'YYYYMMDD')::INTEGER          AS tanggal_key,
    dp.produk_key,
    dpl.pelanggan_key,
    ds.saluran_key,
    c.transaction_id,
    c.harga_satuan,
    c.qty,
    c.total_harga
FROM clean_data c
JOIN dim_produk    dp  ON dp.nama_produk   = c.nama_produk
                      AND dp.kategori      = c.kategori
JOIN dim_pelanggan dpl ON dpl.nama_pelanggan = COALESCE(c.nama_pelanggan, 'Tidak Diketahui')
                      AND dpl.kota           = c.kota
JOIN dim_saluran   ds  ON ds.saluran       = c.saluran
                      AND ds.metode_bayar  = c.metode_bayar;
