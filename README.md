# SQL Server MCP Server

A read-only MCP server that exposes SQL Server metadata and SELECT execution to Claude Desktop via stdio transport. Uses Windows Authentication exclusively — no passwords are stored anywhere.

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10+ | `python --version` |
| ODBC Driver 17 or 18 for SQL Server | [Download from Microsoft](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) |
| Windows Authentication access to target SQL Server | Your Windows login must have at least `VIEW DATABASE STATE` and `SELECT` rights |

## Installation

```powershell
# 1. Clone / copy the project
cd path\to\sql_mcp_server

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Smoke-test (should print driver info to stderr and then wait on stdin)
python server.py
# Press Ctrl+C to exit
```

## Claude Desktop Configuration

Add the following block to your `claude_desktop_config.json`  
(usually at `%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "EG-py-sql-server": {
      "command": "C:\\path\\to\\sql_mcp_server\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\sql_mcp_server\\server.py"]
    }
  }
}
```

Replace `C:\\path\\to\\sql_mcp_server` with the actual absolute path on your machine.  
Restart Claude Desktop after saving the file.

## Available Tools

| Tool | Description |
|---|---|
| `list_databases` | Lists all ONLINE databases on a server |
| `list_tables` | Lists tables with schema and approximate row count |
| `get_table_schema` | Columns, PK, FKs, and indexes for a table |
| `list_stored_procedures` | Lists SPs with creation/modification dates |
| `get_stored_procedure_source` | Full T-SQL source of a stored procedure |
| `list_views` | Lists views with creation/modification dates |
| `get_view_definition` | Full T-SQL source of a view |
| `execute_select` | Runs a SELECT query (capped at 2 000 rows max) |

## Security Notes

- **No write operations are possible.** INSERT, UPDATE, DELETE, DDL, and EXEC statements are rejected by code, not just by database permissions.
- `execute_select` validates the query is a SELECT *before* opening any database connection.
- Every connection is opened per-call and closed immediately after — no connection pool.
- Windows Authentication is the only supported auth method; no password is ever stored or transmitted.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `No supported SQL Server ODBC driver found` | Install ODBC Driver 17 or 18 from Microsoft |
| `Login failed for user` | Ensure your Windows account has SQL Server access |
| `SSL Provider: certificate verify failed` | `TrustServerCertificate=yes` is already set; check network/firewall |
| Tool not appearing in Claude Desktop | Verify the absolute paths in `claude_desktop_config.json` and restart Claude |
