"""list_stored_procedures and get_stored_procedure_source tools."""

import json
from db import execute_query


def list_stored_procedures(server: str, database: str) -> str:
    """Return a JSON array of stored procedures with schema, name, and dates."""
    sql = """
        SELECT
            s.name          AS [schema],
            p.name          AS sp_name,
            p.create_date,
            p.modify_date
        FROM sys.procedures p
        JOIN sys.schemas s
            ON p.schema_id = s.schema_id
        ORDER BY s.name, p.name
    """
    try:
        rows = execute_query(server, database, sql)
        result = [
            {
                "schema": row["schema"],
                "sp_name": row["sp_name"],
                "create_date": str(row["create_date"]),
                "modify_date": str(row["modify_date"]),
            }
            for row in rows
        ]
        return json.dumps(result, ensure_ascii=False)
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})


def get_stored_procedure_source(
    server: str,
    database: str,
    sp_name: str,
    schema: str = "dbo",
) -> str:
    """Return the full T-SQL source of *schema*.*sp_name* as plain text."""
    sql = """
        SELECT m.definition
        FROM sys.sql_modules m
        JOIN sys.objects o
            ON o.object_id = m.object_id
        JOIN sys.schemas s
            ON o.schema_id = s.schema_id
        WHERE o.type = 'P'
          AND o.name = ?
          AND s.name = ?
    """
    try:
        rows = execute_query(server, database, sql, (sp_name, schema))
        if not rows:
            return f"ERROR: Stored procedure [{schema}].[{sp_name}] not found in database [{database}]."
        return rows[0]["definition"] or ""
    except RuntimeError as exc:
        return f"ERROR: {exc}"
