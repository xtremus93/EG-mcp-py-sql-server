# EG-py-sql-server MCP — Complete Setup Guide

This guide walks you through every step required to get the SQL Server MCP server running and connected to Claude Desktop on a Windows machine.

---

## Table of Contents

1. [What this server does](#1-what-this-server-does)
2. [Requirements overview](#2-requirements-overview)
3. [Step 1 — Install Python 3.10+](#step-1--install-python-310)
4. [Step 2 — Install the SQL Server ODBC Driver](#step-2--install-the-sql-server-odbc-driver)
5. [Step 3 — Verify SQL Server access](#step-3--verify-sql-server-access)
6. [Step 4 — Set up the Python virtual environment](#step-4--set-up-the-python-virtual-environment)
7. [Step 5 — Install Python dependencies](#step-5--install-python-dependencies)
8. [Step 6 — Smoke-test the server](#step-6--smoke-test-the-server)
9. [Step 7 — Configure Claude Desktop](#step-7--configure-claude-desktop)
10. [Step 8 — Verify tools appear in Claude Desktop](#step-8--verify-tools-appear-in-claude-desktop)
11. [Troubleshooting](#troubleshooting)

---

## 1. What this server does

This is a **read-only** MCP (Model Context Protocol) server that lets Claude Desktop query a Microsoft SQL Server instance using your Windows login. No passwords are stored anywhere. Claude can:

- Browse databases, tables, views, and stored procedures
- Inspect table schemas (columns, primary keys, foreign keys, indexes)
- Read stored procedure and view source code
- Run SELECT queries (capped at 2 000 rows)

No INSERT, UPDATE, DELETE, or any write operation is possible through any code path.

---

## 2. Requirements overview

| Requirement | Minimum version | Purpose |
|---|---|---|
| Windows 10 / 11 | Any | Windows Authentication support |
| Python | 3.10 | Runtime for the MCP server |
| ODBC Driver for SQL Server | 17 or 18 | Database connectivity |
| Claude Desktop | Latest | MCP client |
| SQL Server | 2016+ | Target database (any edition) |

---

## Step 1 — Install Python 3.10+

> Skip this step if `python --version` already shows 3.10 or higher.

1. Open your browser and go to **https://www.python.org/downloads/windows/**
2. Download the latest **Python 3.x Windows installer (64-bit)**.
3. Run the installer.
   - **Important:** Check **"Add Python to PATH"** on the first screen before clicking Install.
   - Choose **"Install Now"** (default settings are fine).
4. After installation, open a new **PowerShell** window and confirm it works:

```powershell
python --version
# Expected output example: Python 3.12.3
```

---

## Step 2 — Install the SQL Server ODBC Driver

The server requires either **ODBC Driver 18** (preferred) or **ODBC Driver 17** for SQL Server.

### Check if it is already installed

Open **PowerShell** and run:

```powershell
Get-OdbcDriver -Name "ODBC Driver *for SQL Server" | Select-Object Name
```

If you see `ODBC Driver 17 for SQL Server` or `ODBC Driver 18 for SQL Server` listed, skip to Step 3.

### Install ODBC Driver 18 (recommended)

1. Go to: **https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server**
2. Under **"Download ODBC Driver 18 for SQL Server"**, download the **Windows x64** installer (`msodbcsql18.msi`).
3. Run the `.msi` file and follow the prompts (default settings are fine).
4. After installation, re-run the PowerShell check above to confirm the driver appears.

---

## Step 3 — Verify SQL Server access

Before configuring the MCP server, confirm your Windows account can actually connect to the target SQL Server.

1. Open **SQL Server Management Studio (SSMS)** or **Azure Data Studio**.
2. In the connection dialog:
   - **Server name:** your SQL Server hostname or instance (e.g., `MYSERVER` or `MYSERVER\SQLEXPRESS`)
   - **Authentication:** Windows Authentication
3. Click **Connect**.

If the connection succeeds, your Windows login has access and the MCP server will be able to connect.

> If you cannot connect, ask your database administrator to grant your Windows account access to the SQL Server instance.

### Minimum SQL Server permissions required

Your Windows login needs at minimum:

```sql
-- Grant VIEW DATABASE STATE (needed for row count estimates)
GRANT VIEW DATABASE STATE TO [DOMAIN\YourUsername];

-- Grant SELECT on the databases you want to query
-- (your DBA can scope this per-database as needed)
```

---

## Step 4 — Set up the Python virtual environment

A virtual environment keeps the MCP server's dependencies isolated from your system Python.

1. Open **PowerShell**.
2. Navigate to the `sql_mcp_server` folder:

```powershell
cd "D:\Documentos\Claude Code\mcp-server\sql_mcp_server"
```

3. Create the virtual environment:

```powershell
python -m venv .venv
```

4. Activate it:

```powershell
.venv\Scripts\Activate.ps1
```

You should see `(.venv)` appear at the beginning of your PowerShell prompt, confirming the environment is active.

> **If you get a script execution error:** PowerShell may be blocking script execution. Run this once to allow it:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> Then re-run the activation command.

---

## Step 5 — Install Python dependencies

With the virtual environment active, install the required packages:

```powershell
pip install -r requirements.txt
```

This installs:

| Package | Purpose |
|---|---|
| `mcp` | Official Anthropic MCP SDK — handles the stdio protocol with Claude Desktop |
| `pyodbc` | Python driver for connecting to SQL Server via ODBC |

Wait for the installation to complete. You should see `Successfully installed` at the end.

---

## Step 6 — Smoke-test the server

Before connecting Claude Desktop, verify the server starts without errors.

With the virtual environment still active and inside the `sql_mcp_server` folder, run:

```powershell
python server.py
```

**What to expect:**

- A log line on stderr showing the detected ODBC driver, for example:
  ```
  2026-05-10 12:00:00 [INFO] db: SQL Server ODBC driver selected: ODBC Driver 18 for SQL Server
  2026-05-10 12:00:00 [INFO] __main__: Starting SQL Server MCP server (driver: ODBC Driver 18 for SQL Server)
  ```
- The process then waits silently (it is listening on stdin for MCP messages from Claude Desktop).

Press **Ctrl + C** to stop it. If you see the driver log line and no errors, the server is ready.

**If you see `No supported SQL Server ODBC driver found`:** Go back to Step 2 and install the ODBC driver.

---

## Step 7 — Configure Claude Desktop

Now tell Claude Desktop where to find the MCP server.

### 7.1 Find the config file

The Claude Desktop configuration file is located at:

```
%APPDATA%\Claude\claude_desktop_config.json
```

Open it quickly by pasting this into the PowerShell or the Windows Run dialog (`Win + R`):

```powershell
notepad "$env:APPDATA\Claude\claude_desktop_config.json"
```

If the file does not exist yet, create it — Notepad will prompt you to create a new file.

### 7.2 Add the MCP server entry

The file should contain a JSON object. Add or merge the `mcpServers` section shown below.

> **Important:** Use the actual absolute path to your `sql_mcp_server` folder and its `.venv`.

```json
{
  "mcpServers": {
    "EG-py-sql-server": {
      "command": "D:\\Documentos\\Claude Code\\mcp-server\\sql_mcp_server\\.venv\\Scripts\\python.exe",
      "args": [
        "D:\\Documentos\\Claude Code\\mcp-server\\sql_mcp_server\\server.py"
      ]
    }
  }
}
```

**Notes:**
- Use double backslashes (`\\`) in JSON strings on Windows.
- If you already have other servers under `mcpServers`, add `"EG-py-sql-server"` as a new key alongside them — do not replace the existing ones.
- The `command` points to the Python executable **inside the virtual environment**, not the system Python. This ensures the correct packages are available.

### 7.3 Save and restart Claude Desktop

1. Save the file in Notepad (`Ctrl + S`).
2. Fully quit Claude Desktop — right-click the tray icon and choose **Quit**, or use Task Manager to end the process.
3. Reopen Claude Desktop.

---

## Step 8 — Verify tools appear in Claude Desktop

1. Open a new conversation in Claude Desktop.
2. Click the **tools / plug icon** (usually in the bottom-left of the input area).
3. You should see **EG-py-sql-server** listed with all 8 tools:
   - `list_databases`
   - `list_tables`
   - `get_table_schema`
   - `list_stored_procedures`
   - `get_stored_procedure_source`
   - `list_views`
   - `get_view_definition`
   - `execute_select`

### Quick test prompt

Try pasting this into Claude Desktop to confirm end-to-end connectivity:

```
Use the list_databases tool to show me all databases on server MYSERVER
```

Replace `MYSERVER` with your actual SQL Server hostname.

---

## Troubleshooting

### Server does not appear in Claude Desktop

- Confirm the paths in `claude_desktop_config.json` use double backslashes and point to real files.
- Run `python server.py` manually in PowerShell to check for startup errors.
- Make sure you fully restarted Claude Desktop (not just closed the window).

### `No supported SQL Server ODBC driver found`

Install ODBC Driver 18 from the link in Step 2, then restart the server.

### `Login failed for user`

Your Windows account does not have SQL Server access. Contact your DBA or verify the server name is correct (check for named instances like `SERVER\INSTANCENAME`).

### `SSL Provider` / certificate errors

The connection string already includes `TrustServerCertificate=yes` to handle self-signed certificates. If you still see SSL errors, verify there is no network proxy or firewall intercepting the connection.

### `execute_select` rejects my query

The query must begin with `SELECT` (comments and whitespace before it are fine). Stored procedure calls (`EXEC`), DDL, or DML are blocked by design.

### PowerShell reports "cannot be loaded because running scripts is disabled"

Run once in PowerShell as your user:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

Then re-activate the virtual environment and retry.
