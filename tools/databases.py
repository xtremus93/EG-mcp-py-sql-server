"""list_databases tool — returns online databases on a SQL Server instance."""

import json
from db import execute_query


def list_databases(server: str) -> str:
    """Return a JSON array of online database names on *server*."""
    sql = """
        SELECT name
        FROM sys.databases
        WHERE state_desc = 'ONLINE'
        ORDER BY name
    """
    try:
        rows = execute_query(server, "master", sql)
        names = [row["name"] for row in rows]
        return json.dumps(names, ensure_ascii=False)
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})
