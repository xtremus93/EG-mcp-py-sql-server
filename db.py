"""
Connection factory, driver detection, and query executor.
All connections are opened per-call and closed immediately after use.
Windows Authentication (Trusted_Connection) only — no credentials anywhere.
"""

import logging
import pyodbc
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Driver detection — runs once at import time
# ---------------------------------------------------------------------------

_PREFERRED_DRIVERS = [
    "ODBC Driver 18 for SQL Server",
    "ODBC Driver 17 for SQL Server",
]

def _detect_driver() -> str:
    installed = pyodbc.drivers()
    for candidate in _PREFERRED_DRIVERS:
        if candidate in installed:
            logger.info("SQL Server ODBC driver selected: %s", candidate)
            return candidate
    raise RuntimeError(
        "No supported SQL Server ODBC driver found. "
        "Install 'ODBC Driver 18 for SQL Server' or 'ODBC Driver 17 for SQL Server'.\n"
        f"Drivers currently installed: {installed}"
    )

DRIVER: str = _detect_driver()

# ---------------------------------------------------------------------------
# Connection factory
# ---------------------------------------------------------------------------

def _build_connection_string(server: str, database: str) -> str:
    return (
        f"DRIVER={{{DRIVER}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
    )

def get_connection(server: str, database: str) -> pyodbc.Connection:
    """
    Open and return a new pyodbc connection using Windows Authentication.
    Caller is responsible for closing it (use as context manager or explicit .close()).
    """
    conn_str = _build_connection_string(server, database)
    conn = pyodbc.connect(conn_str, timeout=30)
    conn.autocommit = True  # read-only; avoids implicit transaction overhead
    return conn

# ---------------------------------------------------------------------------
# Query executor
# ---------------------------------------------------------------------------

def execute_query(
    server: str,
    database: str,
    sql: str,
    params: tuple = (),
) -> list[dict[str, Any]]:
    """
    Execute a read-only SQL statement and return rows as a list of dicts.
    Connection is always closed before returning (success or error).
    Raises RuntimeError with a structured message on failure.
    """
    conn: pyodbc.Connection | None = None
    try:
        conn = get_connection(server, database)
        cursor = conn.cursor()
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        return [dict(zip(columns, row)) for row in rows]
    except pyodbc.Error as exc:
        state = exc.args[0] if exc.args else "UNKNOWN"
        msg = exc.args[1] if len(exc.args) > 1 else str(exc)
        raise RuntimeError(f"[ODBC {state}] {msg}") from exc
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass


def execute_query_raw(
    server: str,
    database: str,
    sql: str,
    params: tuple = (),
    max_rows: int = 500,
) -> tuple[list[str], list[list[Any]], bool]:
    """
    Execute a SELECT and return (columns, rows_as_lists, truncated).
    Fetches at most max_rows + 1 rows to detect truncation without loading
    the full result set when the table is very large.
    Connection is always closed before returning.
    """
    conn: pyodbc.Connection | None = None
    try:
        conn = get_connection(server, database)
        cursor = conn.cursor()
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description]
        raw = cursor.fetchmany(max_rows + 1)
        truncated = len(raw) > max_rows
        rows = [list(row) for row in raw[:max_rows]]
        return columns, rows, truncated
    except pyodbc.Error as exc:
        state = exc.args[0] if exc.args else "UNKNOWN"
        msg = exc.args[1] if len(exc.args) > 1 else str(exc)
        raise RuntimeError(f"[ODBC {state}] {msg}") from exc
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
