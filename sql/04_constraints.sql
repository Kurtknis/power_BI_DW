-- Constraint dan indeks fact shipment; aman dijalankan ulang.
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_shipment_date;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_shipment_date
    FOREIGN KEY (shipment_date_key) REFERENCES dim_date(date_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_etd;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_etd
    FOREIGN KEY (etd_key) REFERENCES dim_date(date_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_eta;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_eta
    FOREIGN KEY (eta_key) REFERENCES dim_date(date_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_docking_date;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_docking_date
    FOREIGN KEY (docking_date_key) REFERENCES dim_date(date_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_customer;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_customer
    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_product;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_product
    FOREIGN KEY (product_key) REFERENCES dim_product(product_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_vessel;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_vessel
    FOREIGN KEY (vessel_key) REFERENCES dim_vessel(vessel_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_origin_port;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_origin_port
    FOREIGN KEY (origin_port_key) REFERENCES dim_origin_port(origin_port_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_destination_port;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_destination_port
    FOREIGN KEY (destination_port_key) REFERENCES dim_destination_port(destination_port_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_status;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_status
    FOREIGN KEY (status_key) REFERENCES dim_status(status_key);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS fk_fact_packaging;
ALTER TABLE fact_shipment ADD CONSTRAINT fk_fact_packaging
    FOREIGN KEY (packaging_key) REFERENCES dim_packaging(packaging_key);

ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS chk_fact_qty;
ALTER TABLE fact_shipment ADD CONSTRAINT chk_fact_qty CHECK (qty_asli > 0 AND qty_ton > 0);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS chk_fact_price;
ALTER TABLE fact_shipment ADD CONSTRAINT chk_fact_price CHECK (unit_price > 0);
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS chk_fact_value;
ALTER TABLE fact_shipment ADD CONSTRAINT chk_fact_value
    CHECK (total_nilai = ROUND(qty_asli * unit_price, 2));
ALTER TABLE fact_shipment DROP CONSTRAINT IF EXISTS chk_fact_unit;
ALTER TABLE fact_shipment ADD CONSTRAINT chk_fact_unit
    CHECK ((unit = 'kg' AND qty_ton = qty_asli / 1000) OR (unit = 'ton' AND qty_ton = qty_asli));

CREATE INDEX IF NOT EXISTS idx_fact_shipment_date ON fact_shipment(shipment_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_etd ON fact_shipment(etd_key);
CREATE INDEX IF NOT EXISTS idx_fact_eta ON fact_shipment(eta_key);
CREATE INDEX IF NOT EXISTS idx_fact_docking ON fact_shipment(docking_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_customer ON fact_shipment(customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_product ON fact_shipment(product_key);
CREATE INDEX IF NOT EXISTS idx_fact_vessel ON fact_shipment(vessel_key);
CREATE INDEX IF NOT EXISTS idx_fact_origin ON fact_shipment(origin_port_key);
CREATE INDEX IF NOT EXISTS idx_fact_destination ON fact_shipment(destination_port_key);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month ON dim_date(tahun, bulan);
CREATE INDEX IF NOT EXISTS idx_dim_product_category ON dim_product(category);
CREATE INDEX IF NOT EXISTS idx_dim_destination_country ON dim_destination_port(destination_country);
