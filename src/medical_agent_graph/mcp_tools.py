"""医学计算器 MCP 工具加载器。

MCP Server 需要先启动：
    cd Medical-Calculator
    uv run api_server.py
"""

import structlog
from langchain_mcp_adapters.client import MultiServerMCPClient

from src.settings import settings

logger = structlog.get_logger(__name__)

_client: MultiServerMCPClient | None = None
_calculator_tools: list | None = None


async def get_calculator_tools() -> list:
    """懒加载 MCP 计算器工具，全局只加载一次。"""
    global _client, _calculator_tools
    if _calculator_tools is None:
        _client = MultiServerMCPClient({
            "medical-calculator": {
                "transport": "streamable_http",
                "url": settings.mcp_calculator_url,
            }
        })
        _calculator_tools = await _client.get_tools()
        logger.info(
            "MCP 计算器工具加载完成",
            tools=[tool.name for tool in _calculator_tools],
        )
    return _calculator_tools
