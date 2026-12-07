-- =============================================================================
-- 02_dimensions.sql
-- Membuat dan mengisi 4 tabel dimensi:
--   dim_tanggal   — dimensi kalender lengkap (surrogate key integer YYYYMMDD)
--   dim_produk    — dimensi produk & kategori
--   dim_pelanggan — dimensi pelanggan berdasarkan nama + kota
--   dim_saluran   — dimensi saluran & metode pembayaran
--
-- Idempotent: DROP ... IF EXISTS sebelum CREATE.
-- Semua tabel menggunakan surrogate key (SERIAL) + kolom business key terpisah.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- dim_tanggal
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dim_tanggal CASCADE;

CREATE TABLE dim_tanggal (
    tanggal_key     INTEGER         PRIMARY KEY,  -- format YYYYMMDD, ex: 20230115
    tanggal         DATE            NOT NULL UNIQUE,
    hari            SMALLINT        NOT NULL,     -- 1–31
    bulan           SMALLINT        NOT NULL,     -- 1–12
    nama_bulan      VARCHAR(15)     NOT NULL,
    kuartal         SMALLINT        NOT NULL,     -- 1–4
    tahun           SMALLINT        NOT NULL,
    nama_hari       VARCHAR(10)     NOT NULL,     -- Senin–Minggu (id)
    is_weekend      BOOLEAN         NOT NULL,
    minggu_tahun    SMALLINT        NOT NULL      -- ISO week number 1–53
);

COMMENT ON TABLE dim_tanggal IS 'Dimensi kalender; grain = satu hari; surrogate key = YYYYMMDD integer';

-- Generate semua hari dalam rentang data 2023-01-01 s.d. 2024-12-31
INSERT INTO dim_tanggal
    (tanggal_key, tanggal, hari, bulan, nama_bulan, kuartal, tahun,
     nama_hari, is_weekend, minggu_tahun)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::INTEGER          AS tanggal_key,
    d::DATE                                  AS tanggal,
    EXTRACT(DAY   FROM d)::SMALLINT          AS hari,
    EXTRACT(MONTH FROM d)::SMALLINT          AS bulan,
    TO_CHAR(d, 'TMMonth')                    AS nama_bulan,
    EXTRACT(QUARTER FROM d)::SMALLINT        AS kuartal,
    EXTRACT(YEAR  FROM d)::SMALLINT          AS tahun,
    CASE EXTRACT(ISODOW FROM d)
        WHEN 1 THEN 'Senin'
        WHEN 2 THEN 'Selasa'
        WHEN 3 THEN 'Rabu'
        WHEN 4 THEN 'Kamis'
        WHEN 5 THEN 'Jumat'
        WHEN 6 THEN 'Sabtu'
        WHEN 7 THEN 'Minggu'
    END                                      AS nama_hari,
    EXTRACT(ISODOW FROM d) IN (6, 7)         AS is_weekend,
    EXTRACT(WEEK FROM d)::SMALLINT           AS minggu_tahun
FROM generate_series(
    '2023-01-01'::DATE,
    '2024-12-31'::DATE,
    '1 day'::INTERVAL
) AS gs(d);

-- ---------------------------------------------------------------------------
-- dim_produk
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dim_produk CASCADE;

CREATE TABLE dim_produk (
    produk_key      SERIAL          PRIMARY KEY,
    nama_produk     VARCHAR(100)    NOT NULL,
    kategori        VARCHAR(50)     NOT NULL,
    UNIQUE (nama_produk, kategori)
);

COMMENT ON TABLE dim_produk IS 'Dimensi produk; grain = kombinasi unik nama_produk + kategori';

INSERT INTO dim_produk (nama_produk, kategori)
SELECT DISTINCT nama_produk, kategori
FROM   clean_data
ORDER  BY kategori, nama_produk;

-- ---------------------------------------------------------------------------
-- dim_pelanggan
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dim_pelanggan CASCADE;

CREATE TABLE dim_pelanggan (
    pelanggan_key   SERIAL          PRIMARY KEY,
    nama_pelanggan  VARCHAR(150)    NOT NULL,
    kota            VARCHAR(60)     NOT NULL,
    UNIQUE (nama_pelanggan, kota)
);

COMMENT ON TABLE dim_pelanggan IS 'Dimensi pelanggan; grain = kombinasi unik nama + kota; "Tidak Diketahui" mewakili pelanggan anonim';

INSERT INTO dim_pelanggan (nama_pelanggan, kota)
SELECT DISTINCT
    COALESCE(nama_pelanggan, 'Tidak Diketahui') AS nama_pelanggan,
    kota
FROM   clean_data
ORDER  BY nama_pelanggan, kota;

-- ---------------------------------------------------------------------------
-- dim_saluran
-- ---------------------------------------------------------------------------
DROP TABLE IF EXISTS dim_saluran CASCADE;

CREATE TABLE dim_saluran (
    saluran_key     SERIAL          PRIMARY KEY,
    saluran         VARCHAR(20)     NOT NULL,
    metode_bayar    VARCHAR(30)     NOT NULL,
    UNIQUE (saluran, metode_bayar)
);

COMMENT ON TABLE dim_saluran IS 'Dimensi saluran penjualan; grain = kombinasi unik saluran + metode_bayar';

INSERT INTO dim_saluran (saluran, metode_bayar)
SELECT DISTINCT saluran, metode_bayar
FROM   clean_data
ORDER  BY saluran, metode_bayar;
