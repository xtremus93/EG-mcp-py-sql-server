"""execute_select tool — validated, capped, read-only SELECT execution."""

import json
import re
import decimal
import datetime
from db import execute_query_raw

_MAX_ALLOWED_ROWS = 2000
_DEFAULT_MAX_ROWS = 500

# Matches leading whitespace, single-line (--) and block (/* */) SQL comments,
# then captures the first keyword. Used to verify the query is a SELECT.
_LEADING_COMMENT_RE = re.compile(
    r"""
    ^                           # start of string
    (?:
        \s+                     # whitespace
      | --[^\n]*                # single-line comment
      | /\*.*?\*/               # block comment (non-greedy)
    )*
    (\w+)                       # first keyword
    """,
    re.VERBOSE | re.DOTALL | re.IGNORECASE,
)


def _validate_select(query: str) -> str | None:
    """
    Return an error message string if *query* is not a SELECT statement,
    or None if the query is acceptable.
    Validation happens entirely in Python — no connection is opened.
    """
    match = _LEADING_COMMENT_RE.match(query)
    if not match:
        return "Invalid query: could not determine statement type."
    first_keyword = match.group(1).upper()
    if first_keyword != "SELECT":
        return (
            f"Rejected: only SELECT statements are permitted. "
            f"Got '{first_keyword}'. No connection was opened."
        )
    return None


def _serialize(value):
    """Convert non-JSON-native types to strings."""
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return value.hex()
    return value  # str, int, float, bool, None are already JSON-native


def execute_select(
    server: str,
    database: str,
    query: str,
    max_rows: int = _DEFAULT_MAX_ROWS,
) -> str:
    """
    Execute *query* against *database* on *server* and return a JSON object:
      { columns, rows, row_count, truncated }

    Rejects non-SELECT queries before opening any connection.
    Caps result rows at min(max_rows, 2000).
    """
    # --- 1. Validate row cap before touching the database --------------------
    try:
        max_rows = int(max_rows)
    except (TypeError, ValueError):
        max_rows = _DEFAULT_MAX_ROWS

    if max_rows > _MAX_ALLOWED_ROWS:
        return json.dumps(
            {
                "error": (
                    f"max_rows {max_rows} exceeds the allowed maximum of "
                    f"{_MAX_ALLOWED_ROWS}. Reduce your limit and retry."
                )
            }
        )
    if max_rows < 1:
        max_rows = _DEFAULT_MAX_ROWS

    # --- 2. Validate query is SELECT — no connection opened yet --------------
    error = _validate_select(query)
    if error:
        return json.dumps({"error": error})

    # --- 3. Execute ----------------------------------------------------------
    try:
        columns, rows, truncated = execute_query_raw(
            server, database, query, max_rows=max_rows
        )

        # Serialize each value to a JSON-safe type
        safe_rows = [[_serialize(v) for v in row] for row in rows]

        return json.dumps(
            {
                "columns": columns,
                "rows": safe_rows,
                "row_count": len(safe_rows),
                "truncated": truncated,
            },
            ensure_ascii=False,
        )
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})
