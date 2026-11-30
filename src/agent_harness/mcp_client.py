"""Minimal MCP stdio client used by the registered bridge tool."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call_sales_summary() -> dict[str, Any]:
    env = dict(os.environ)
    server = StdioServerParameters(command=sys.executable, args=["-m", "agent_harness.mcp_server"], env=env)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("get_sales_summary", arguments={})
            if getattr(result, "structuredContent", None):
                return dict(result.structuredContent)
            text = "".join(getattr(item, "text", "") for item in result.content)
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {"value": parsed}


def call_sales_summary_sync() -> dict[str, Any]:
    return asyncio.run(call_sales_summary())

