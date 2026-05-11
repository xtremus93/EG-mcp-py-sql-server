"""list_tables and get_table_schema tools."""

import json
from db import execute_query


def list_tables(server: str, database: str) -> str:
    """Return a JSON array of tables with schema, name, and approximate row count."""
    sql = """
        SELECT
            s.name          AS [schema],
            t.name          AS table_name,
            COALESCE(
                SUM(p.row_count), 0
            )               AS row_count
        FROM sys.tables t
        JOIN sys.schemas s
            ON t.schema_id = s.schema_id
        LEFT JOIN sys.dm_db_partition_stats p
            ON p.object_id = t.object_id
           AND p.index_id IN (0, 1)
        GROUP BY s.name, t.name
        ORDER BY s.name, t.name
    """
    try:
        rows = execute_query(server, database, sql)
        result = [
            {
                "schema": row["schema"],
                "table_name": row["table_name"],
                "row_count": row["row_count"],
            }
            for row in rows
        ]
        return json.dumps(result, ensure_ascii=False)
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})


def get_table_schema(
    server: str,
    database: str,
    table: str,
    schema: str = "dbo",
) -> str:
    """
    Return a JSON object describing the full schema of *schema*.*table*:
    columns, primary key, foreign keys, and indexes.
    """
    try:
        columns = _get_columns(server, database, table, schema)
        primary_key = _get_primary_key(server, database, table, schema)
        foreign_keys = _get_foreign_keys(server, database, table, schema)
        indexes = _get_indexes(server, database, table, schema)

        result = {
            "columns": columns,
            "primary_key": primary_key,
            "foreign_keys": foreign_keys,
            "indexes": indexes,
        }
        return json.dumps(result, ensure_ascii=False, default=str)
    except RuntimeError as exc:
        return json.dumps({"error": str(exc)})


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _get_columns(server: str, database: str, table: str, schema: str) -> list[dict]:
    sql = """
        SELECT
            c.name                              AS column_name,
            tp.name                             AS data_type,
            c.max_length,
            c.is_nullable,
            c.is_identity,
            dc.definition                       AS default_value
        FROM sys.columns c
        JOIN sys.tables t
            ON c.object_id = t.object_id
        JOIN sys.schemas s
            ON t.schema_id = s.schema_id
        JOIN sys.types tp
            ON c.user_type_id = tp.user_type_id
        LEFT JOIN sys.default_constraints dc
            ON c.default_object_id = dc.object_id
        WHERE t.name = ? AND s.name = ?
        ORDER BY c.column_id
    """
    rows = execute_query(server, database, sql, (table, schema))
    return [
        {
            "column_name": row["column_name"],
            "data_type": row["data_type"],
            "max_length": row["max_length"],
            "is_nullable": bool(row["is_nullable"]),
            "is_identity": bool(row["is_identity"]),
            "default_value": row["default_value"],
        }
        for row in rows
    ]


def _get_primary_key(server: str, database: str, table: str, schema: str) -> list[str]:
    sql = """
        SELECT c.name AS column_name
        FROM sys.indexes i
        JOIN sys.index_columns ic
            ON ic.object_id = i.object_id
           AND ic.index_id  = i.index_id
        JOIN sys.columns c
            ON c.object_id  = ic.object_id
           AND c.column_id  = ic.column_id
        JOIN sys.tables t
            ON t.object_id  = i.object_id
        JOIN sys.schemas s
            ON t.schema_id  = s.schema_id
        WHERE i.is_primary_key = 1
          AND t.name = ? AND s.name = ?
        ORDER BY ic.key_ordinal
    """
    rows = execute_query(server, database, sql, (table, schema))
    return [row["column_name"] for row in rows]


def _get_foreign_keys(server: str, database: str, table: str, schema: str) -> list[dict]:
    sql = """
        SELECT
            fk.name                         AS fk_name,
            cp.name                         AS column_name,
            tr.name                         AS referenced_table,
            cr.name                         AS referenced_column
        FROM sys.foreign_keys fk
        JOIN sys.foreign_key_columns fkc
            ON fkc.constraint_object_id = fk.object_id
        JOIN sys.tables tp
            ON tp.object_id = fk.parent_object_id
        JOIN sys.schemas sp
            ON tp.schema_id = sp.schema_id
        JOIN sys.columns cp
            ON cp.object_id = fkc.parent_object_id
           AND cp.column_id = fkc.parent_column_id
        JOIN sys.tables tr
            ON tr.object_id = fk.referenced_object_id
        JOIN sys.columns cr
            ON cr.object_id = fkc.referenced_object_id
           AND cr.column_id = fkc.referenced_column_id
        WHERE tp.name = ? AND sp.name = ?
        ORDER BY fk.name, fkc.constraint_column_id
    """
    rows = execute_query(server, database, sql, (table, schema))
    return [
        {
            "fk_name": row["fk_name"],
            "column": row["column_name"],
            "referenced_table": row["referenced_table"],
            "referenced_column": row["referenced_column"],
        }
        for row in rows
    ]


def _get_indexes(server: str, database: str, table: str, schema: str) -> list[dict]:
    sql = """
        SELECT
            i.name          AS index_name,
            i.type_desc,
            i.is_unique,
            c.name          AS column_name,
            ic.key_ordinal
        FROM sys.indexes i
        JOIN sys.index_columns ic
            ON ic.object_id = i.object_id
           AND ic.index_id  = i.index_id
        JOIN sys.columns c
            ON c.object_id  = ic.object_id
           AND c.column_id  = ic.column_id
        JOIN sys.tables t
            ON t.object_id  = i.object_id
        JOIN sys.schemas s
            ON t.schema_id  = s.schema_id
        WHERE i.is_primary_key = 0        -- PK already returned separately
          AND i.type > 0                  -- exclude heaps (type = 0)
          AND t.name = ? AND s.name = ?
        ORDER BY i.name, ic.key_ordinal
    """
    rows = execute_query(server, database, sql, (table, schema))

    # Group columns under their index
    index_map: dict[str, dict] = {}
    for row in rows:
        name = row["index_name"]
        if name not in index_map:
            index_map[name] = {
                "index_name": name,
                "type_desc": row["type_desc"],
                "is_unique": bool(row["is_unique"]),
                "columns": [],
            }
        index_map[name]["columns"].append(row["column_name"])

    return list(index_map.values())
