from src.rag_engine.engine import get_query_engine


async def search_knowledge_base(query: str) -> str:
    """
    在知识库中搜索关于项目文档、ADK、MCP 或 LlamaIndex 的相关信息。
    此工具执行语义搜索，不包含推理能力。所有的推理和查询优化应由调用者（Agent）完成。

    Args:
        query: 优化后的搜索查询语句。

    Returns:
        str: 搜索到的相关详细回答（上下文）。
    """
    query_engine = get_query_engine()
    response = query_engine.query(query)
    return str(response)


rag_toolset = [search_knowledge_base]
