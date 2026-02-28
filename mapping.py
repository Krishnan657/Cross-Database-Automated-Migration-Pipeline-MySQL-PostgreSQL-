
# mapping.py
"""
MySQL -> PostgreSQL datatype mapping utilities.

Usage
-----
from mapping import map_type, build_enum_check

pg_type = map_type("VARCHAR(255)")
# -> "VARCHAR(255)"

pg_type = map_type("INT UNSIGNED")
# -> "BIGINT" (widened to avoid overflow when unsigned)

pg_type = map_type("TINYINT(1)")
# -> "BOOLEAN"

pg_type = map_type("DECIMAL(10,2)")
# -> "NUMERIC(10,2)"

pg_type = map_type("JSON")
# -> "JSONB"

pg_type = map_type("BLOB")
# -> "BYTEA"

# ENUM example (application chooses the CHECK clause)
values = ["A", "B", "C"]
check_clause = build_enum_check("status", values)
# -> "CHECK (status IN ('A','B','C'))"
"""

import re
from typing import Optional, Tuple, List

# --------------------------
# Core canonical map (base)
# --------------------------
# These are base canonical names; length/precision applied later where relevant.
_BASE_MAP = {
    # Numeric families
    "TINYINT": "SMALLINT",     # will become BOOLEAN when display width == 1
    "SMALLINT": "SMALLINT",
    "MEDIUMINT": "INTEGER",    # no MEDIUMINT in PG; map to INTEGER
    "INT": "INTEGER",
    "INTEGER": "INTEGER",
    "BIGINT": "BIGINT",
    "FLOAT": "DOUBLE PRECISION",   # MySQL FLOAT can be 32-bit; PG "real" is 32-bit.
                                   # For safety, prefer DOUBLE PRECISION unless you know ranges.
    "DOUBLE": "DOUBLE PRECISION",
    "DOUBLE PRECISION": "DOUBLE PRECISION",
    "DECIMAL": "NUMERIC",
    "NUMERIC": "NUMERIC",
    "BIT": "BIT",                   # may be transformed depending on length

    # Character / text
    "CHAR": "CHAR",
    "VARCHAR": "VARCHAR",
    "TINYTEXT": "TEXT",
    "TEXT": "TEXT",
    "MEDIUMTEXT": "TEXT",
    "LONGTEXT": "TEXT",

    # Temporal
    "DATE": "DATE",
    "DATETIME": "TIMESTAMP",        # timezone handling is app-level; PG TIMESTAMP (w/o TZ)
    "TIMESTAMP": "TIMESTAMP",
    "TIME": "TIME",
    "YEAR": "SMALLINT",             # No YEAR type in PG; store as SMALLINT (1901..2155 typical)

    # Binary / JSON
    "BINARY": "BYTEA",
    "VARBINARY": "BYTEA",
    "TINYBLOB": "BYTEA",
    "BLOB": "BYTEA",
    "MEDIUMBLOB": "BYTEA",
    "LONGBLOB": "BYTEA",
    "JSON": "JSONB",

    # Boolean
    "BOOLEAN": "BOOLEAN",
    "BOOL": "BOOLEAN",

    # Other
    "ENUM": "TEXT",                 # use build_enum_check() for constraints
    "SET": "TEXT",                  # simple mapping; multi-select stored comma-separated (app-level)
    "GEOMETRY": "TEXT",             # without PostGIS; with PostGIS, map externally to geometry/geography
}

# Regex to extract base type and optional (len[,scale])
_LEN_RE = re.compile(
    r"^\s*([A-Za-z ]+)\s*(?:\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\))?\s*$"
)

def _parse_type(mysql_type: str) -> Tuple[str, Optional[int], Optional[int]]:
    """
    Parse "TYPE(len[,scale])" -> (base_upper, len, scale)
    Examples:
      "VARCHAR(255)" -> ("VARCHAR", 255, None)
      "DECIMAL(10,2)" -> ("DECIMAL", 10, 2)
      "INT" -> ("INT", None, None)
      "TINYINT(1)" -> ("TINYINT", 1, None)
    """
    t = mysql_type.strip().upper()
    # Drop multiple spaces
    t = re.sub(r"\s+", " ", t)
    m = _LEN_RE.match(t)
    if not m:
        return t, None, None
    base, length, scale = m.group(1).strip(), m.group(2), m.group(3)
    length_i = int(length) if length is not None else None
    scale_i = int(scale) if scale is not None else None
    return base, length_i, scale_i

def _contains_unsigned(mysql_type: str) -> bool:
    return "UNSIGNED" in mysql_type.upper()

def _contains_zerofill(mysql_type: str) -> bool:
    return "ZEROFILL" in mysql_type.upper()

def _is_tinyint_boolean(base: str, length: Optional[int]) -> bool:
    # Common convention: TINYINT(1) used as boolean in MySQL
    return base == "TINYINT" and (length == 1 or length is None)

def _bit_mapping(length: Optional[int]) -> str:
    # BIT(1) -> BIT(1) or BOOLEAN (optional). We keep BIT(n) for generality.
    # If you want boolean for BIT(1), adjust here.
    if not length or length <= 1:
        return "BIT(1)"
    return f"BIT({length})"

def _char_like(base: str) -> bool:
    return base in {"CHAR", "VARCHAR"}

def _text_family(base: str) -> bool:
    return base in {"TINYTEXT", "TEXT", "MEDIUMTEXT", "LONGTEXT"}

def _binary_like(base: str) -> bool:
    return base in {"BINARY", "VARBINARY"}

def _blob_family(base: str) -> bool:
    return base in {"TINYBLOB", "BLOB", "MEDIUMBLOB", "LONGBLOB"}

def _numeric_family(base: str) -> bool:
    return base in {"TINYINT", "SMALLINT", "MEDIUMINT", "INT", "INTEGER", "BIGINT"}

def _float_family(base: str) -> bool:
    return base in {"FLOAT", "DOUBLE", "DOUBLE PRECISION"}

def _decimal_family(base: str) -> bool:
    return base in {"DECIMAL", "NUMERIC"}

def normalize_mysql_type(mysql_type: str) -> str:
    """
    Return a normalized, trimmed, uppercase MySQL type string.
    """
    return re.sub(r"\s+", " ", mysql_type.strip()).upper()

def map_type(mysql_type: str) -> str:
    """
    Convert a MySQL column type string to a PostgreSQL type string.

    Rules:
      - Applies _BASE_MAP first.
      - Preserves VARCHAR/CHAR length where present.
      - DECIMAL/NUMERIC keep precision/scale.
      - TINYINT(1) -> BOOLEAN.
      - Unsigned integers are widened by one step (INT UNSIGNED -> BIGINT).
      - Binary & blob families -> BYTEA.
      - JSON -> JSONB.
      - DATETIME/TIMESTAMP -> TIMESTAMP (no tz).
      - ENUM/SET -> TEXT (use build_enum_check for constraints if needed).
      - Unknown types -> TEXT (safe fallback).
    """
    t_norm = normalize_mysql_type(mysql_type)
    unsigned = _contains_unsigned(t_norm)
    zerofill = _contains_zerofill(t_norm)  # not used; formatting concern only

    # Strip UNSIGNED/ZEROFILL for parsing
    t_clean = t_norm.replace("UNSIGNED", "").replace("ZEROFILL", "").strip()
    base, length, scale = _parse_type(t_clean)

    # Handle special cases first
    if base == "BOOLEAN" or base == "BOOL":
        return "BOOLEAN"

    if base == "BIT":
        return _bit_mapping(length)

    if _binary_like(base) or _blob_family(base):
        return "BYTEA"

    if base == "JSON":
        return "JSONB"

    if base in {"DATETIME", "TIMESTAMP"}:
        return "TIMESTAMP"

    if base == "TIME":
        return "TIME"

    if base == "YEAR":
        return "SMALLINT"

    if base == "ENUM":
        # Store as TEXT; caller may add CHECK constraint with build_enum_check()
        return "TEXT"

    if base == "SET":
        # Store as TEXT (comma-separated semantics are app-level)
        return "TEXT"

    # Text family collapses to TEXT
    if _text_family(base):
        return "TEXT"

    # CHAR/VARCHAR keep length if present
    if _char_like(base):
        if length:
            return f"{_BASE_MAP[base]}({length})"
        return _BASE_MAP[base]

    # DECIMAL/NUMERIC keep precision/scale if present
    if _decimal_family(base):
        if length and scale is not None:
            return f"NUMERIC({length},{scale})"
        if length:
            return f"NUMERIC({length})"
        return "NUMERIC"

    # FLOAT/DOUBLE families
    if _float_family(base):
        # If you truly need 32-bit float, switch to "REAL" explicitly
        # For safety, keep "DOUBLE PRECISION"
        return "DOUBLE PRECISION"

    # Integer families with UNSIGNED widening
    if _numeric_family(base):
        # TINYINT(1) used as BOOLEAN in many MySQL schemas
        if _is_tinyint_boolean(base, length):
            return "BOOLEAN"

        # Base mapping first
        pg_int = _BASE_MAP.get(base, "INTEGER")

        # Widen if UNSIGNED to avoid overflow
        if unsigned:
            # TINYINT UNSIGNED -> SMALLINT (already SMALLINT; no change)
            # SMALLINT UNSIGNED -> INTEGER
            # MEDIUMINT UNSIGNED -> INTEGER (already mapped)
            # INT/INTEGER UNSIGNED -> BIGINT
            # BIGINT UNSIGNED -> NUMERIC(20) to preserve full range
            if base in {"SMALLINT"}:
                pg_int = "INTEGER"
            elif base in {"INT", "INTEGER", "MEDIUMINT"}:
                pg_int = "BIGINT"
            elif base == "BIGINT":
                pg_int = "NUMERIC(20)"  # safer than BIGINT for unsigned BigInt
            # TINYINT already SMALLINT; keep

        return pg_int

    # DECIMAL keyword sometimes appears as "FIXED" (rare old alias)
    if base == "FIXED":
        if length and scale is not None:
            return f"NUMERIC({length},{scale})"
        if length:
            return f"NUMERIC({length})"
        return "NUMERIC"

    # Default / unknown safe fallback
    return _BASE_MAP.get(base, "TEXT")

# --------------------------
# Optional DDL helpers
# --------------------------
def build_enum_check(column_name: str, allowed: List[str]) -> str:
    """
    Build a PostgreSQL CHECK constraint for ENUM-like behavior.

    Example:
        build_enum_check("status", ["NEW","OPEN","CLOSED"])
        -> "CHECK (status IN ('NEW','OPEN','CLOSED'))"
    """
    esc = [s.replace("'", "''") for s in allowed]
    in_list = ",".join(f"'{v}'" for v in esc)
    return f"CHECK ({column_name} IN ({in_list}))"

def build_set_note(column_name: str) -> str:
    """
    Return a note describing how MySQL SET was mapped.
    (You may store comma-separated values in TEXT, or redesign to junction table.)
    """
    return (
        f"-- NOTE: MySQL SET for column '{column_name}' was mapped to TEXT. "
        "Consider normalizing to a separate table or using an array with a check."
    )

# --------------------------
# Quick self-test (optional)
# --------------------------
if __name__ == "__main__":
    samples = [
        "TINYINT(1)",
        "TINYINT",
        "SMALLINT UNSIGNED",
        "MEDIUMINT",
        "INT",
        "INT UNSIGNED",
        "BIGINT UNSIGNED",
        "DECIMAL(10,2)",
        "VARCHAR(255)",
        "CHAR(10)",
        "TEXT",
        "DATETIME",
        "TIMESTAMP",
        "DATE",
        "TIME",
        "YEAR",
        "BLOB",
        "VARBINARY(64)",
        "JSON",
        "ENUM('A','B')",
        "BIT(1)",
        "BIT(8)",
        "DOUBLE",
        "FLOAT",
        "GEOMETRY",
        "UNKNOWN_TYPE(12)",
    ]
    for s in samples:
        print(f"{s:20s} -> {map_type(s)}")
