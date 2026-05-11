"""list_views and get_view_definition tools."""

import json
from db import execute_query


def list_views(server: str, database: str) -> str:
    """Return a JSON array of views with schema, name, and dates."""
    sql = """
        SELECT
            s.name          AS [schema],
            v.name          AS view_name,
            v.create_date,
            v.modify_date
        FROM sys.views v
        JOIN sys.schemas s
            ON v.schema_id = s.schema_id
        ORDER BY s.name, v.name
    """
    try:
        rows = execute_query(server, database, sql)
        result = [
            {
                "schema": row["schema"],
                "view_name": row["view_name"],
                "create_date": str(row["create_date"]),
                "modify_date": str(row["modify_date"]),
            }
            for row in rows
        ]
        return json.dumps(result, ensure_ascii=False)
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})


def get_view_definition(
    server: str,
    database: str,
    view_name: str,
    schema: str = "dbo",
) -> str:
    """Return the full T-SQL source of *schema*.*view_name* as plain text."""
    sql = """
        SELECT m.definition
        FROM sys.sql_modules m
        JOIN sys.objects o
            ON o.object_id = m.object_id
        JOIN sys.schemas s
            ON o.schema_id = s.schema_id
        WHERE o.type = 'V'
          AND o.name = ?
          AND s.name = ?
    """
    try:
        rows = execute_query(server, database, sql, (view_name, schema))
        if not rows:
            return f"ERROR: View [{schema}].[{view_name}] not found in database [{database}]."
        return rows[0]["definition"] or ""
    except RuntimeError as exc:
        return f"ERROR: {exc}"
