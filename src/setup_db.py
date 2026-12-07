"""
Jalankan sekali untuk membuat role dan database warehouse.
Butuh akses superuser PostgreSQL (user postgres atau peer-trusted role).

Penggunaan:
    PGPASSWORD=<password_postgres> python src/setup_db.py

Atau tanpa password jika metode auth adalah trust/peer:
    python src/setup_db.py
"""

import os
import sys
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

load_dotenv()

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = os.getenv("POSTGRES_PORT", "5432")
PG_ADMIN_USER = os.getenv("POSTGRES_ADMIN_USER", "postgres")
PG_ADMIN_PASSWORD = os.getenv("POSTGRES_ADMIN_PASSWORD", "")

TARGET_DB = os.getenv("POSTGRES_DB", "datawarehouse")
TARGET_USER = os.getenv("POSTGRES_USER", "dwuser")
TARGET_PASS = os.getenv("POSTGRES_PASSWORD", "dwpassword")


def run(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)


def main():
    print(f"Menghubungkan ke PostgreSQL sebagai {PG_ADMIN_USER}@{PG_HOST}:{PG_PORT} ...")
    try:
        conn = psycopg2.connect(
            host=PG_HOST,
            port=int(PG_PORT),
            dbname="postgres",
            user=PG_ADMIN_USER,
            password=PG_ADMIN_PASSWORD,
        )
    except psycopg2.OperationalError as e:
        print(f"Koneksi gagal: {e}")
        print(
            "\nTips: set POSTGRES_ADMIN_USER dan POSTGRES_ADMIN_PASSWORD di .env, "
            "atau jalankan dengan: PGPASSWORD=<pw> python src/setup_db.py"
        )
        sys.exit(1)

    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)

    print(f"Membuat role '{TARGET_USER}' ...")
    run(conn, f"DO $$ BEGIN "
              f"  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{TARGET_USER}') THEN "
              f"    CREATE ROLE {TARGET_USER} WITH LOGIN PASSWORD '{TARGET_PASS}'; "
              f"  END IF; "
              f"END $$;")

    print(f"Membuat database '{TARGET_DB}' ...")
    cur = conn.cursor()
    cur.execute(f"SELECT 1 FROM pg_database WHERE datname = '{TARGET_DB}'")
    if not cur.fetchone():
        cur.execute(f"CREATE DATABASE {TARGET_DB} OWNER {TARGET_USER}")
        print(f"  Database '{TARGET_DB}' berhasil dibuat.")
    else:
        print(f"  Database '{TARGET_DB}' sudah ada, dilewati.")
    cur.close()

    run(conn, f"GRANT ALL PRIVILEGES ON DATABASE {TARGET_DB} TO {TARGET_USER};")

    conn.close()
    print("Setup selesai.")


if __name__ == "__main__":
    main()
