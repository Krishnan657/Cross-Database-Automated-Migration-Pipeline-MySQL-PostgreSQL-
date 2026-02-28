# test_pg.py
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()  # if you're using .env

PG_HOST = os.getenv("PG_HOST", "localhost")
PG_PORT = int(os.getenv("PG_PORT", "5432"))
PG_DB   = os.getenv("PG_DB", "target_db")
PG_USER = os.getenv("PG_USER", "postgres")
PG_PASS = os.getenv("PG_PASSWORD")  # No default -> forces you to set it

if not PG_PASS:
    raise RuntimeError("PG_PASSWORD not set. Use .env or set env var and retry.")

try:
    conn = psycopg2.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=PG_USER, password=PG_PASS
    )
    print(f"✅ PostgreSQL connection OK: {PG_USER}@{PG_HOST}:{PG_PORT}/{PG_DB}")
    conn.close()
except Exception as e:
    print("❌ PostgreSQL connection failed:", e)