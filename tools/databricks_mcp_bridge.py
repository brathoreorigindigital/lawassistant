import json
import os
from pathlib import Path
from typing import Any, Dict, List

from databricks_mcp import DatabricksMCPClient
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

# Load root and backend env files when present so MCP can reuse existing Databricks settings.
ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env", override=False)
load_dotenv(ROOT_DIR / "backend" / ".env", override=False)

mcp = FastMCP("databricks-mcp-bridge")


def _normalize_host(host: str) -> str:
    value = host.strip()
    if not value:
        raise ValueError("DATABRICKS_HOST is required, e.g. https://adb-xxxx.azuredatabricks.net")
    return value.rstrip("/")


def _resolve_server_url(server_url: str) -> str:
    if server_url and server_url.strip():
        return server_url.strip()

    default_url = os.getenv("DATABRICKS_MCP_SERVER_URL", "").strip()
    if not default_url:
        raise ValueError(
            "No server_url provided and DATABRICKS_MCP_SERVER_URL is not set. "
            "Pass server_url explicitly or configure DATABRICKS_MCP_SERVER_URL."
        )
    return default_url


def _safe_json_loads(raw: str) -> Dict[str, Any]:
    text = (raw or "").strip()
    if not text:
        return {}
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("arguments_json must decode to a JSON object")
    return parsed


@mcp.tool()
def build_managed_mcp_url(
    server_kind: str,
    catalog: str = "",
    schema: str = "",
    genie_space_id: str = "",
    connection_name: str = "",
    host: str = "",
) -> str:
    """Build a Databricks managed MCP URL.

    server_kind values:
    - uc_functions
    - vector_search
    - genie
    - external
    """
    resolved_host = _normalize_host(host or os.getenv("DATABRICKS_HOST", ""))
    kind = (server_kind or "").strip().lower()

    if kind == "uc_functions":
        if not catalog or not schema:
            raise ValueError("catalog and schema are required for uc_functions")
        return f"{resolved_host}/api/2.0/mcp/functions/{catalog}/{schema}"

    if kind == "vector_search":
        if not catalog or not schema:
            raise ValueError("catalog and schema are required for vector_search")
        return f"{resolved_host}/api/2.0/mcp/vector-search/{catalog}/{schema}"

    if kind == "genie":
        if not genie_space_id:
            raise ValueError("genie_space_id is required for genie")
        return f"{resolved_host}/api/2.0/mcp/genie/{genie_space_id}"

    if kind == "external":
        if not connection_name:
            raise ValueError("connection_name is required for external")
        return f"{resolved_host}/api/2.0/mcp/external/{connection_name}"

    raise ValueError(
        "Unsupported server_kind. Use one of: uc_functions, vector_search, genie, external"
    )


@mcp.tool()
def list_remote_tools(server_url: str = "") -> List[Dict[str, Any]]:
    """List tools available on a Databricks MCP endpoint."""
    resolved_url = _resolve_server_url(server_url)
    client = DatabricksMCPClient(server_url=resolved_url)
    tools = client.list_tools()

    serialized: List[Dict[str, Any]] = []
    for tool in tools:
        serialized.append(
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema,
            }
        )

    return serialized


@mcp.tool()
def call_remote_tool(
    tool_name: str,
    arguments_json: str = "{}",
    server_url: str = "",
) -> Dict[str, Any]:
    """Call a tool on a Databricks MCP endpoint.

    arguments_json must be a JSON object string.
    """
    if not tool_name or not tool_name.strip():
        raise ValueError("tool_name is required")

    resolved_url = _resolve_server_url(server_url)
    args = _safe_json_loads(arguments_json)

    client = DatabricksMCPClient(server_url=resolved_url)
    result = client.call_tool(tool_name=tool_name.strip(), arguments=args)

    content = []
    for item in result.content:
        item_payload = {"type": getattr(item, "type", None)}
        if hasattr(item, "text"):
            item_payload["text"] = item.text
        if hasattr(item, "data"):
            item_payload["data"] = item.data
        content.append(item_payload)

    return {
        "isError": bool(result.isError),
        "content": content,
    }


if __name__ == "__main__":
    mcp.run()
