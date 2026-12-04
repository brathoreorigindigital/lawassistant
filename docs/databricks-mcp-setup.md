# Databricks AI Dev Kit MCP Setup

This workspace is configured with a local MCP bridge server:

- MCP config: `.vscode/mcp.json`
- Bridge server: `tools/databricks_mcp_bridge.py`

## What this gives you

From Copilot MCP, you can now:

1. Build Databricks managed MCP endpoint URLs
2. List tools available on a Databricks MCP endpoint
3. Call those tools directly from this workspace

## One-time prerequisites

1. Install Databricks CLI and authenticate:

```powershell
# If not installed already
winget install Databricks.DatabricksCLI

# Login using your profile
# Replace DEFAULT with your preferred profile name if needed
databricks auth login --profile DEFAULT
```

2. Update `.vscode/mcp.json` with your workspace host:

- `DATABRICKS_HOST`: `https://adb-<workspace-id>.<region>.azuredatabricks.net`
- `DATABRICKS_CONFIG_PROFILE`: profile used in Databricks CLI

Optional:

- `DATABRICKS_MCP_SERVER_URL`: default MCP endpoint URL to avoid passing `server_url` each time

## Managed MCP URL patterns

Use `build_managed_mcp_url` tool with one of these kinds:

- `uc_functions` -> `/api/2.0/mcp/functions/{catalog}/{schema}`
- `vector_search` -> `/api/2.0/mcp/vector-search/{catalog}/{schema}`
- `genie` -> `/api/2.0/mcp/genie/{genie_space_id}`
- `external` -> `/api/2.0/mcp/external/{connection_name}`

## Typical workflow

1. Build the endpoint URL (`build_managed_mcp_url`)
2. Discover available tools (`list_remote_tools`)
3. Execute a specific tool (`call_remote_tool`)

## Notes

- The bridge relies on Databricks SDK auth resolution, so CLI profile-based auth is recommended.
- If your endpoint requires OAuth-only mode, ensure your Databricks auth method supports it.
- Keep secrets out of source control; use CLI profile or environment variables.
