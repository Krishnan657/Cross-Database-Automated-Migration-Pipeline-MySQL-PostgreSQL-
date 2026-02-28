
# migration.py (PATCHED - Option A)
import time
import pandas as pd
from sqlalchemy import inspect, text
# CHANGED: import engine objects, not getters
from db_connection import mysql_engine, postgres_engine
from logger import get_logger

logger = get_logger("migration")

DDL_TEMPLATE = """
CREATE TABLE IF NOT EXISTS {tbl} (
  id INTEGER PRIMARY KEY,
  name VARCHAR(50),
  amount NUMERIC(10,2),
  created_at DATE
);
"""

def _ensure_target_table(pg_conn, table_name: str):
    pg_conn.execute(text(DDL_TEMPLATE.format(tbl=table_name)))

def _truncate(pg_conn, table_name: str):
    pg_conn.execute(text(f"TRUNCATE TABLE {table_name};"))

def migrate_one_table(table_name: str) -> tuple[int, int]:
    # use the imported engine objects directly
    start = time.time()

    # Extract (ordered for deterministic checksum)
    df = pd.read_sql(
        f"SELECT id, name, amount, created_at FROM {table_name} ORDER BY id",
        mysql_engine,
    )
    src_cnt = len(df)

    # Prepare target table atomically
    with postgres_engine.begin() as dst:
        _ensure_target_table(dst, table_name)
        _truncate(dst, table_name)

    if src_cnt == 0:
        logger.info(f"{table_name}: no rows to migrate")
        return 0, 0

    # Load
    df.to_sql(
        table_name,
        postgres_engine,
        if_exists="append",
        index=False,
        method="multi",
        chunksize=1000,
    )
    dur = time.time() - start
    logger.info(f"{table_name}: migrated {src_cnt} rows in {dur:.2f}s")
    return src_cnt, src_cnt

def migrate_all_tables(prefix: str = "table_"):
    # discover tables from MySQL
    insp = inspect(mysql_engine)
    tables = [t for t in insp.get_table_names() if t.startswith(prefix)]
    if not tables:
        tables = [f"{prefix}{i}" for i in range(1, 101)]  # fallback

    for t in tables:
        try:
            migrate_one_table(t)
        except Exception as e:
            logger.exception(f"{t}: migration failed: {e}")

if __name__ == "__main__":
    migrate_all_tables(prefix="table_")
