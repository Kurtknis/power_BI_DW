-- =============================================================================
-- 01_clean_data_ddl.sql
-- Mendefinisikan ulang tabel clean_data dengan DDL eksplisit.
-- Dijalankan oleh etl.py secara otomatis, file ini hanya sebagai dokumentasi
-- dan referensi idempotent jika tabel perlu dibuat ulang secara manual.
-- =============================================================================

DROP TABLE IF EXISTS clean_data CASCADE;

CREATE TABLE clean_data (
    clean_id        SERIAL          PRIMARY KEY,
    transaction_id  VARCHAR(10)     NOT NULL,
    tanggal         DATE            NOT NULL,
    nama_produk     VARCHAR(100)    NOT NULL,
    kategori        VARCHAR(50)     NOT NULL,
    harga_satuan    INTEGER         NOT NULL,
    qty             SMALLINT        NOT NULL,
    total_harga     INTEGER         NOT NULL,
    nama_pelanggan  VARCHAR(150),
    kota            VARCHAR(60)     NOT NULL,
    metode_bayar    VARCHAR(30)     NOT NULL,
    saluran         VARCHAR(20)     NOT NULL,

    CONSTRAINT chk_harga_positif  CHECK (harga_satuan > 0),
    CONSTRAINT chk_qty_positif    CHECK (qty > 0),
    CONSTRAINT chk_total_cocok    CHECK (total_harga = harga_satuan * qty)
);

COMMENT ON TABLE  clean_data IS 'Data transaksi bersih hasil ETL dari transaksi_raw.csv';
COMMENT ON COLUMN clean_data.clean_id       IS 'Surrogate key internal ETL';
COMMENT ON COLUMN clean_data.transaction_id IS 'ID transaksi asli dari sumber (unik setelah cleansing)';
COMMENT ON COLUMN clean_data.total_harga    IS 'Selalu = harga_satuan * qty, dikoreksi saat ETL';
