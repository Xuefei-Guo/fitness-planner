"""
MCP Client factory module
================================================================================
Summary
-------
Central module that wires up MCP stdio servers to the rest of the application.
Provides three things:

1. **Server registry** (`_ALL_SERVER_CONFIGS`)
   Defines command/args for each MCP server (calculator, exercise, nutrition).
   `make_client(servers)` instantiates a `MultiServerMCPClient` restricted to
   the requested subset, avoiding unnecessary stdio processes.

2. **Async → sync bridge** (`run_async`)
   LangGraph nodes and Streamlit callbacks are synchronous. `run_async(coro)`
   executes any async coroutine safely by spinning up a dedicated thread with
   its own `asyncio.run()` event loop, fully isolated from any outer loop
   (e.g., Streamlit's or Jupyter's).  Exceptions propagate normally.

3. **Tool-call helpers** (`call_tool`, `parse_tool_result`, `get_tools_for_agent`)
   - `parse_tool_result` normalises the raw content-block list returned by
     `tool.ainvoke()` into a plain Python dict or list, handling both single-
     and multi-block responses.
   - `call_tool` looks up a named tool inside a client, invokes it, and returns
     the parsed result.  Accepts an optional pre-fetched `tools` list so that
     callers who already hold the tool list (e.g. after a prior `get_tools()`
     call) can skip the redundant stdio round-trip.
   - `get_tools_for_agent` is a convenience wrapper that returns all
     LangChain-compatible tools from a given set of servers, ready to pass
     directly to `create_agent`.
"""

import sys
import os
import asyncio
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient

BASE_DIR = Path(__file__).parent.parent
PYTHON = sys.executable   # Use venv Python so mcp / fastmcp are importable


# Subprocess environment: inject project root into PYTHONPATH so MCP servers
# can import from utils/, database/, etc.
_SERVER_ENV = {**os.environ, "PYTHONPATH": str(BASE_DIR)}


# Shared bounded executor for async->sync bridging to avoid creating
# unbounded short-lived threads under concurrent requests.
_ASYNC_BRIDGE_EXECUTOR = ThreadPoolExecutor(max_workers=8, thread_name_prefix="mcp-async")


# ─── Server configs ──────────────────────────────────────────────────────────

_ALL_SERVER_CONFIGS = {
    "calculator": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "calculator_server.py")],
        "transport": "stdio",
        "env": _SERVER_ENV,
    },
    "exercise": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "exercise_server.py")],
        "transport": "stdio",
        "env": _SERVER_ENV,
    },
    "nutrition": {
        "command": PYTHON,
        "args": [str(BASE_DIR / "mcp_servers" / "nutrition_server.py")],
        "transport": "stdio",
        "env": _SERVER_ENV,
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
    future = _ASYNC_BRIDGE_EXECUTOR.submit(asyncio.run, coro)
    return future.result()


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


async def call_tool(client: MultiServerMCPClient, tool_name: str, args: dict, *, tools: list | None = None) -> Any:
    """Look up a tool by name, invoke it, and return the parsed result.

    Pass a pre-fetched `tools` list to avoid a redundant `get_tools()` call
    when the caller already holds the tool list from a prior invocation.
    """
    if tools is None:
        tools = await client.get_tools()
    tools_by_name = {t.name: t for t in tools}
    if tool_name not in tools_by_name:
        raise ValueError(f"Tool '{tool_name}' not found. Available: {list(tools_by_name)}")
    raw = await tools_by_name[tool_name].ainvoke(args)
    return parse_tool_result(raw)


async def get_tools_for_agent(servers: list[str]) -> list:
    """Return all LangChain-compatible tools from the given servers, ready to pass to `create_agent`."""
    client = make_client(servers)
    return await client.get_tools()
