
# validation.py
import pandas as pd
import hashlib
from db_connection import mysql_engine, postgres_engine  # make sure these exist

def _df_checksum(df: pd.DataFrame) -> str:
    """
    Compute a stable row-wise checksum over id|name|amount|created_at (YYYY-MM-DD).
    Ensures types are normalized so MySQL/PostgreSQL formatting differences don't affect the hash.
    """
    tmp = df.copy()
    cols = ["id", "name", "amount", "created_at"]

    # Ensure required columns exist
    missing = [c for c in cols if c not in tmp.columns]
    if missing:
        raise ValueError(f"Missing columns for checksum: {missing}")

    tmp = tmp[cols]
    tmp["id"] = tmp["id"].astype(str)
    tmp["name"] = tmp["name"].astype(str)
    # keep amount as string to preserve scale/format across DBs
    tmp["amount"] = tmp["amount"].astype(str)
    tmp["created_at"] = pd.to_datetime(tmp["created_at"]).dt.strftime("%Y-%m-%d")

    lines = (tmp["id"] + "|" + tmp["name"] + "|" + tmp["amount"] + "|" + tmp["created_at"]).tolist()
    joined = "\n".join(lines)
    return hashlib.md5(joined.encode("utf-8")).hexdigest()

def validate_table(table_name: str, sample_rows: int = 0, do_checksum: bool = True):
    """
    Validate a single table by:
      1) comparing row counts
      2) optional content checksum on either full table or a sample (ordered by id)

    Args:
        table_name: e.g., "table_1"
        sample_rows: 0 for full checksum; >0 to checksum only first N rows (ordered by id)
        do_checksum: False to skip checksum and only compare counts

    Returns:
        (ok: bool, message: str)
    """
    ms = mysql_engine
    pg = postgres_engine

    try:
        # --- Row counts ---
        src_cnt = pd.read_sql(f"SELECT COUNT(*) AS c FROM {table_name}", ms)["c"][0]
        dst_cnt = pd.read_sql(f"SELECT COUNT(*) AS c FROM {table_name}", pg)["c"][0]
        if src_cnt != dst_cnt:
            return False, f"[{table_name}] Row count mismatch (src={src_cnt}, dst={dst_cnt})"

        if not do_checksum:
            return True, f"[{table_name}] Counts match ({dst_cnt}); checksum skipped"

        # --- Deterministic subset/full read for checksum ---
        limit_clause = f" LIMIT {int(sample_rows)}" if sample_rows and sample_rows > 0 else ""
        order = " ORDER BY id"
        q = f"SELECT id, name, amount, created_at FROM {table_name}{order}{limit_clause}"

        src_df = pd.read_sql(q, ms)
        dst_df = pd.read_sql(q, pg)

        if len(src_df) != len(dst_df):
            return False, f"[{table_name}] Row subset mismatch for checksum (src={len(src_df)}, dst={len(dst_df)})"

        h_src = _df_checksum(src_df)
        h_dst = _df_checksum(dst_df)
        if h_src != h_dst:
            return False, f"[{table_name}] Checksum mismatch (src={h_src}, dst={h_dst})"

        scope = f"sample({len(src_df)})" if sample_rows and sample_rows > 0 else "full"
        return True, f"[{table_name}] Counts match ({dst_cnt}); checksum {scope} OK"

    except Exception as e:
        return False, f"[{table_name}] Validation error: {e}"

# -------------------------
# Run as a script
# -------------------------
if __name__ == "__main__":
    all_ok = True
    for i in range(1, 101):
        table = f"table_{i}"
        ok, msg = validate_table(table)
        print(ok, msg)
        if not ok:
            all_ok = False
    if all_ok:
        print("✅ All tables validated successfully.")
    else:
        print("❌ One or more tables failed validation. See messages above.")
