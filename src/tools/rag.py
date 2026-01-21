from typing import Annotated, List
from pydantic import Field
from google.adk.tools import ToolContext
from langchain_core.documents import Document

from rag_engine import RAGEngine

# 初始化 RAGEngine
# 注意：这会在导入时执行初始化，可能会比较耗时。
rag_engine = RAGEngine()
rag_engine.setup()
rag_engine.build_knowledge_base()


async def search_knowledge_base(
    query: Annotated[str, Field(description="用于搜索知识库的查询语句")],
    tool_context: ToolContext,
) -> str:
    """
    搜索知识库以查找与查询相关的信息。
    返回最相关的文档片段。

    Args:
        query (str): 用户的查询语句。
    Returns:
        str: 包含相关文档内容的字符串。
    """
    if not rag_engine.retriever:
        return "错误：知识库未初始化。"

    user_id = "system"
    results: List[Document] = rag_engine.retriever.hybrid_search(query, user_id=user_id)

    if not results:
        return "未找到相关信息。"

    # 手动序列化结果，提取内容和元数据
    response = []
    for i, doc in enumerate(results):
        source = doc.metadata.get("source", "Unknown Source")
        page = doc.metadata.get("page", "N/A")
        score = doc.metadata.get("rrf_score", 0.0)
        retrieval_score = doc.metadata.get("retrieval_score", 0)
        response.append(
            f"## Result {i + 1} (Source: {source}, Page: {page}, RRF Score: {score:.4f}, Retrieval Score: {retrieval_score}):\n\n{doc.page_content}\n"
        )

    return "\n".join(response)


async def add_document_to_knowledge_base(
    file_path: Annotated[str, Field(description="待上传文件的本地绝对路径")],
    tool_context: ToolContext,
) -> str:
    """
    将用户上传的文件处理并添加到该用户的知识库中。
    """
    user_id = "system"
    try:
        rag_engine.ingest_document(file_path, user_id)
        return f"文件 {file_path} 已成功处理并添加到您的知识库 (User: {user_id})。"
    except Exception as e:
        return f"处理文件时出错: {str(e)}"
