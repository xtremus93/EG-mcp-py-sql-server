"""
MCP server entry point — SQL Server read-only tools over stdio transport.
Run with: python server.py
"""

import logging
import sys
from pathlib import Path

# Make the package root importable when executed directly
sys.path.insert(0, str(Path(__file__).parent))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import mcp.types as types

from db import DRIVER  # triggers driver detection; will exit loudly if missing
from tools.databases import list_databases
from tools.tables import list_tables, get_table_schema
from tools.procedures import list_stored_procedures, get_stored_procedure_source
from tools.views import list_views, get_view_definition
from tools.select import execute_select

# ---------------------------------------------------------------------------
# Logging — stderr so it doesn't pollute the stdio MCP channel
# ---------------------------------------------------------------------------

logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
logger.info("Starting SQL Server MCP server (driver: %s)", DRIVER)

# ---------------------------------------------------------------------------
# Server instance
# ---------------------------------------------------------------------------

app = Server("EG-py-sql-server")

# ---------------------------------------------------------------------------
# Tool registry
# ---------------------------------------------------------------------------

@app.list_tools()
async def handle_list_tools() -> list[Tool]:
    return [
        Tool(
            name="list_databases",
            description=(
                "List all ONLINE databases on a SQL Server instance "
                "(Windows Authentication)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {
                        "type": "string",
                        "description": "SQL Server hostname or instance (e.g. 'MYSERVER' or 'MYSERVER\\SQLEXPRESS').",
                    },
                },
                "required": ["server"],
            },
        ),
        Tool(
            name="list_tables",
            description="List all user tables in a database with approximate row counts.",
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                },
                "required": ["server", "database"],
            },
        ),
        Tool(
            name="get_table_schema",
            description=(
                "Get the full schema of a table: columns, primary key, "
                "foreign keys, and indexes."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                    "table": {"type": "string", "description": "Table name (without schema prefix)."},
                    "schema": {"type": "string", "default": "dbo", "description": "Schema name (default: dbo)."},
                },
                "required": ["server", "database", "table"],
            },
        ),
        Tool(
            name="list_stored_procedures",
            description="List all stored procedures in a database with creation and modification dates.",
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                },
                "required": ["server", "database"],
            },
        ),
        Tool(
            name="get_stored_procedure_source",
            description="Return the full T-SQL source code of a stored procedure.",
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                    "sp_name": {"type": "string", "description": "Stored procedure name (without schema prefix)."},
                    "schema": {"type": "string", "default": "dbo"},
                },
                "required": ["server", "database", "sp_name"],
            },
        ),
        Tool(
            name="list_views",
            description="List all views in a database with creation and modification dates.",
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                },
                "required": ["server", "database"],
            },
        ),
        Tool(
            name="get_view_definition",
            description="Return the full T-SQL source code of a view.",
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                    "view_name": {"type": "string"},
                    "schema": {"type": "string", "default": "dbo"},
                },
                "required": ["server", "database", "view_name"],
            },
        ),
        Tool(
            name="execute_select",
            description=(
                "Execute a read-only SELECT query against a database. "
                "Non-SELECT statements are rejected before any connection is opened. "
                "Results are capped at max_rows (default 500, max 2000)."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "server": {"type": "string"},
                    "database": {"type": "string"},
                    "query": {"type": "string", "description": "A SELECT statement to execute."},
                    "max_rows": {
                        "type": "integer",
                        "default": 500,
                        "description": "Maximum rows to return (1–2000).",
                    },
                },
                "required": ["server", "database", "query"],
            },
        ),
    ]


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

@app.call_tool()
async def handle_call_tool(
    name: str,
    arguments: dict,
) -> list[types.TextContent]:

    try:
        result = _dispatch(name, arguments)
    except Exception as exc:  # noqa: BLE001 — last-resort safety net
        logger.exception("Unhandled error in tool '%s'", name)
        result = f'{{"error": "Internal server error: {exc}"}}'

    return [TextContent(type="text", text=result)]


def _dispatch(name: str, args: dict) -> str:
    match name:
        case "list_databases":
            return list_databases(
                server=args["server"],
            )
        case "list_tables":
            return list_tables(
                server=args["server"],
                database=args["database"],
            )
        case "get_table_schema":
            return get_table_schema(
                server=args["server"],
                database=args["database"],
                table=args["table"],
                schema=args.get("schema", "dbo"),
            )
        case "list_stored_procedures":
            return list_stored_procedures(
                server=args["server"],
                database=args["database"],
            )
        case "get_stored_procedure_source":
            return get_stored_procedure_source(
                server=args["server"],
                database=args["database"],
                sp_name=args["sp_name"],
                schema=args.get("schema", "dbo"),
            )
        case "list_views":
            return list_views(
                server=args["server"],
                database=args["database"],
            )
        case "get_view_definition":
            return get_view_definition(
                server=args["server"],
                database=args["database"],
                view_name=args["view_name"],
                schema=args.get("schema", "dbo"),
            )
        case "execute_select":
            return execute_select(
                server=args["server"],
                database=args["database"],
                query=args["query"],
                max_rows=args.get("max_rows", 500),
            )
        case _:
            return f'{{"error": "Unknown tool: {name}"}}'


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options(),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
