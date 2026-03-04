from typing import Annotated, List
import logging
from pydantic import Field
from google.adk.tools import ToolContext
from langchain_community.utilities import DuckDuckGoSearchAPIWrapper

logger = logging.getLogger(__name__)

# 初始化搜索包装器
# 使用 max_results 代替 k
search_wrapper = DuckDuckGoSearchAPIWrapper(max_results=1)

async def web_search(
    query: Annotated[str, Field(description="用于进行网络搜索的查询语句")],
    tool_context: ToolContext,
) -> str:
    """
    通过 DuckDuckGo 进行网络搜索以获取最新信息。
    返回搜索结果的摘要列表。

    Args:
        query (str): 搜索查询语句。
    Returns:
        str: 包含搜索结果标题、链接和摘要的内容。
    """
    logger.info(f"Executing web search for query: {query}")
    try:
        # 使用 LangChain 的包装器获取结果
        # results() 返回一个字典列表，包含 'snippet', 'title', 'link'
        results_list = search_wrapper.results(query, max_results=5)
        
        if not results_list:
            return "未找到相关的网络搜索结果。"

        formatted_results = []
        for i, r in enumerate(results_list):
            title = r.get("title", "No Title")
            link = r.get("link", "No Link")
            snippet = r.get("snippet", "No Content")
            formatted_results.append(
                f"## Search Result {i + 1}\n"
                f"**Title**: {title}\n"
                f"**Link**: {link}\n"
                f"**Snippet**: {snippet}\n"
            )

        return "\n".join(formatted_results)

    except Exception as e:
        logger.error(f"Web search failed: {e}")
        return f"网络搜索过程中发生错误: {str(e)}"
