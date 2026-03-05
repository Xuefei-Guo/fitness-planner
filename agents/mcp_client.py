"""
MCP Client factory module.

In langchain-mcp-adapters 0.2.1, MultiServerMCPClient is no longer an async
context manager. Each get_tools() / tool.ainvoke() call spawns its own stdio
session, so we instantiate the client once and call get_tools() freely.

run_async() bridges async coroutines into synchronous LangGraph nodes by
running asyncio.run() in a dedicated thread, isolating it from any outer
event loop (e.g. Streamlit's).
"""

import sys
import asyncio
import threading
import json
from pathlib import Path
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

BASE_DIR = Path(__file__).parent.parent
PYTHON = sys.executable   # Use venv Python so mcp / fastmcp are importable


# ─── Server configs ──────────────────────────────────────────────────────────

_ALL_SERVER_CONFIGS = {
    "calculator": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "calculator_server.py")],
        "transport": "stdio",
    },
    "exercise": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "exercise_server.py")],
        "transport": "stdio",
    },
    "nutrition": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "nutrition_server.py")],
        "transport": "stdio",
    },
}


def make_client(servers: list[str] | None = None) -> MultiServerMCPClient:
    """
    Instantiate a MultiServerMCPClient.
    servers: restrict to a subset of server names; None means all servers.
    """
    configs = (
        {k: v for k, v in _ALL_SERVER_CONFIGS.items() if k in servers}
        if servers
        else _ALL_SERVER_CONFIGS
    )
    return MultiServerMCPClient(configs)


# ─── Async → Sync bridge ─────────────────────────────────────────────────────

def run_async(coro) -> Any:
    """
    Safely run an async coroutine from a synchronous context
    (LangGraph node / Streamlit). Runs asyncio.run() in a new thread
    to avoid conflicts with any existing event loop.
    """
    result: list[Any] = []
    exc: list[BaseException] = []

    def _target():
        try:
            result.append(asyncio.run(coro))
        except BaseException as e:  # noqa: BLE001
            exc.append(e)

    t = threading.Thread(target=_target)
    t.start()
    t.join()

    if exc:
        raise exc[0]
    return result[0]


# ─── Tool call helpers ───────────────────────────────────────────────────────

def parse_tool_result(raw: Any) -> Any:
    """
    MCP tool.ainvoke() returns a list of content blocks. Two shapes occur:

    1. Single block (tool returns a dict):
       [{'type': 'text', 'text': '{"bmi": 24.5}', 'id': '...'}]
       → parse the text field to a dict

    2. Multiple blocks (tool returns a list, one block per element):
       [{'type': 'text', 'text': '{"id":1}'}, {'type':'text','text':'{"id":2}'}]
       → parse each block independently and return a list
    """
    if not isinstance(raw, list):
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return raw
        return raw

    # Collect text from all content blocks
    texts = [block.get("text", "") for block in raw if isinstance(block, dict) and "text" in block]

    if not texts:
        return raw

    if len(texts) == 1:
        # Single block: parse directly
        try:
            return json.loads(texts[0])
        except json.JSONDecodeError:
            return texts[0]
    else:
        # Multiple blocks: parse each independently and collect into a list
        result = []
        for text in texts:
            try:
                result.append(json.loads(text))
            except json.JSONDecodeError:
                result.append(text)
        return result


async def call_tool(client: MultiServerMCPClient, tool_name: str, args: dict) -> Any:
    """Look up a tool by name, invoke it, and return the parsed result."""
    tools = await client.get_tools()
    tools_by_name = {t.name: t for t in tools}
    if tool_name not in tools_by_name:
        raise ValueError(f"Tool '{tool_name}' not found. Available: {list(tools_by_name)}")
    raw = await tools_by_name[tool_name].ainvoke(args)
    return parse_tool_result(raw)


async def get_tools_for_agent(servers: list[str]) -> list:
    """Return all LangChain-compatible tools from the given servers for use with create_react_agent."""
    client = make_client(servers)
    return await client.get_tools()
