-- =============================================================================
-- 04_constraints.sql
-- Menambahkan FK, index, dan constraint yang belum ada di DDL awal.
-- Idempotent: pakai DO $$ ... IF NOT EXISTS.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- FK: fact_penjualan → dim_tanggal
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'fk_fact_tanggal'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT fk_fact_tanggal
            FOREIGN KEY (tanggal_key) REFERENCES dim_tanggal(tanggal_key);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- FK: fact_penjualan → dim_produk
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'fk_fact_produk'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT fk_fact_produk
            FOREIGN KEY (produk_key) REFERENCES dim_produk(produk_key);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- FK: fact_penjualan → dim_pelanggan
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'fk_fact_pelanggan'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT fk_fact_pelanggan
            FOREIGN KEY (pelanggan_key) REFERENCES dim_pelanggan(pelanggan_key);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- FK: fact_penjualan → dim_saluran
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'fk_fact_saluran'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT fk_fact_saluran
            FOREIGN KEY (saluran_key) REFERENCES dim_saluran(saluran_key);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- CHECK constraint pada fact_penjualan
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'chk_fact_total'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT chk_fact_total
            CHECK (total_harga = harga_satuan * qty);
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'chk_fact_harga'
          AND table_name = 'fact_penjualan'
    ) THEN
        ALTER TABLE fact_penjualan
            ADD CONSTRAINT chk_fact_harga
            CHECK (harga_satuan > 0 AND qty > 0);
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Index untuk performa query analitik
-- ---------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_fact_tanggal_key   ON fact_penjualan (tanggal_key);
CREATE INDEX IF NOT EXISTS idx_fact_produk_key    ON fact_penjualan (produk_key);
CREATE INDEX IF NOT EXISTS idx_fact_pelanggan_key ON fact_penjualan (pelanggan_key);
CREATE INDEX IF NOT EXISTS idx_fact_saluran_key   ON fact_penjualan (saluran_key);
CREATE INDEX IF NOT EXISTS idx_fact_transaction   ON fact_penjualan (transaction_id);

CREATE INDEX IF NOT EXISTS idx_dim_tanggal_tahun  ON dim_tanggal (tahun);
CREATE INDEX IF NOT EXISTS idx_dim_tanggal_bulan  ON dim_tanggal (tahun, bulan);
CREATE INDEX IF NOT EXISTS idx_dim_produk_kat     ON dim_produk   (kategori);
CREATE INDEX IF NOT EXISTS idx_dim_pel_kota       ON dim_pelanggan(kota);
