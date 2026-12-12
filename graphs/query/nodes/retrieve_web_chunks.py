import asyncio
import logging

from langchain_core.documents import Document
from langchain_core.tools import ToolException
from langchain_tavily import TavilySearch

import core.config as config
from core.graphs.query.state import QueryState

logger = logging.getLogger(__name__)


def retrieve_web_chunks(state: QueryState) -> dict[str, list[Document]]:
    """网络检索商品信息"""
    if not config.TAVILY_API_KEY:
        logger.warning("未配置 TAVILY_API_KEY，跳过网络检索")
        return {"web_chunks": []}

    query = state["resolved_question"]
    try:
        search = TavilySearch(
            tavily_api_key=config.TAVILY_API_KEY,
            max_results=config.TAVILY_SEARCH_LIMIT,
            search_depth="basic",
            include_answer=False,
            handle_tool_error=False,
        )
        response = asyncio.run(
            asyncio.wait_for(
                search.ainvoke({"query": query}),
                timeout=config.TAVILY_SEARCH_TIMEOUT,
            )
        )
        if "error" in response:
            logger.warning("Tavily 网络检索失败: %s", response["error"])
            return {"web_chunks": []}

        chunks = [
            Document(
                id=result.get("id") or result["url"],
                page_content=result["content"],
                metadata={
                    "title": result["title"],
                    "url": result["url"],
                    "score": result["score"],
                },
            )
            for result in response["results"]
        ]
    except (TimeoutError, ToolException, KeyError, TypeError, ValueError) as error:
        logger.warning("Tavily 网络检索失败 (%s): %s", type(error).__name__, error)
        return {"web_chunks": []}

    return {"web_chunks": chunks}
