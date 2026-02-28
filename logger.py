# logger.py
import logging
from logging.handlers import RotatingFileHandler
import os

# Path to log file
LOG_FILE = os.path.join(os.getcwd(), "migration.log")

def get_logger(name: str = "migration", level: int = logging.INFO) -> logging.Logger:
    """
    Returns a configured logger.
    Safe to call many times — handler duplication is prevented.
    """
    logger = logging.getLogger(name)

    # If already configured once, return it (prevents double logs)
    if logger.handlers:
        return logger

    logger.setLevel(level)

    # -------------- File Handler (Rotating) --------------
    file_handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=5_000_000,   # 5MB rotation
        backupCount=3,        # keeps 3 old logs
        encoding="utf-8"
    )
    file_handler.setLevel(level)

    # -------------- Console Handler --------------
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)

    # -------------- Log Format --------------
    log_format = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(name)s - %(message)s"
    )
    file_handler.setFormatter(log_format)
    console_handler.setFormatter(log_format)

    # -------------- Attach Handlers --------------
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


# ------------ Optional Convenience Functions ------------
def log_success(table: str):
    get_logger().info(f"{table} migrated successfully.")


def log_failure(table: str):
    get_logger().error(f"{table} migration failed.")


# ------------ SHOW OUTPUT WHEN RUN DIRECTLY ------------
if __name__ == "__main__":
    log_success("TEST_TABLE")
    log_failure("TEST_TABLE")
    print("✔ Logger executed. Check console and migration.log file.")