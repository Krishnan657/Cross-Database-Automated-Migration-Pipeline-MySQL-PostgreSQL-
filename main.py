
# main.py
import time
from migration import migrate_all_tables
from validation import validate_table
from logger import log_success, log_failure

def run_pipeline():
    t0 = time.time()
    print("🚀 Starting migration...")
    migrate_all_tables(prefix="table_")
    print("✅ Migration completed. Starting validation...\n")

    passed = 0
    failed = 0

    for i in range(1, 101):
        table_name = f"table_{i}"
        try:
            ok, msg = validate_table(table_name)  # sample_rows=0 -> full checksum
            print(msg)
            if ok:
                log_success(table_name)
                passed += 1
            else:
                log_failure(table_name)
                failed += 1
        except Exception as e:
            log_failure(table_name)
            failed += 1
            print(f"❌ Error in {table_name}: {e}")

    dur = time.time() - t0
    print("\n──────── Validation Summary ────────")
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"⏱  Total time: {dur:.2f}s")
    print("────────────────────────────────────")

if __name__ == "__main__":
    run_pipeline()
