"""MCP tools for the owner assistant, loaded at runtime from every configured server.

The MCP adapter gives async-only tools. The assistant runs synchronously,
so each tool is wrapped in a sync StructuredTool that runs the call with
asyncio.run(). Each server is loaded on its own: if one server is down or
misconfigured, its tools are skipped and the others still load.
"""
import asyncio

from langchain_core.tools import StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from config import MCP_TOOL_ALLOWLIST, mcp_servers_config


def _sync_wrap(remote_tool) -> StructuredTool:
    def run(**kwargs):
        return asyncio.run(remote_tool.ainvoke(kwargs))

    return StructuredTool(
        name=remote_tool.name,
        description=remote_tool.description,
        args_schema=remote_tool.args_schema,
        func=run,
        response_format="content",
    )


def load_mcp_tools() -> list:
    """Tools from every server in mcp_servers_config(), one server at a time."""
    tools = []
    for name, conn in mcp_servers_config().items():
        try:
            loaded = asyncio.run(MultiServerMCPClient({name: conn}).get_tools())
        except Exception as e:  # server down, bad token, command missing, etc.
            print(f"[mcp] {name} tools unavailable: {type(e).__name__}: {e}")
            continue
        allowed = MCP_TOOL_ALLOWLIST.get(name)
        if allowed is not None:
            loaded = [t for t in loaded if t.name in allowed]
        tools.extend(_sync_wrap(t) for t in loaded)
    return tools
