from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ---------- MySQL ----------
mysql_url = URL.create(
    drivername="mysql+pymysql",
    username="root",
    password="Cfg@12345678",   # raw, safe with URL.create
    host="localhost",
    port=3306,
    database="source_db",
)
mysql_engine = create_engine(mysql_url)

# ---------- PostgreSQL ----------
pg_url = URL.create(
    drivername="postgresql+psycopg2",
    username="postgres",
    password="Cfg@12345678",
    host="localhost",
    port=5432,
    database="target_db",
)
postgres_engine = create_engine(pg_url)

if __name__ == "__main__":
    # MySQL test
    try:
        with mysql_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            print("✅ MySQL Connected Successfully!")
    except Exception as e:
        print("❌ MySQL Connection Failed:", e)

    # PostgreSQL test
    try:
        with postgres_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            print("✅ PostgreSQL Connected Successfully!")
    except Exception as e:
        print("❌ PostgreSQL Connection Failed:", e)