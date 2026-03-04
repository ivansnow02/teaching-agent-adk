from typing import Annotated, List
from pydantic import Field
from google.adk.tools import ToolContext
from langchain_core.documents import Document

from rag_engine import RAGEngine

# Lazy initialization avoids event loop conflicts during module import
_rag_engine: RAGEngine | None = None


def get_rag_engine() -> RAGEngine:
    global _rag_engine
    if _rag_engine is None:
        _rag_engine = RAGEngine()
        _rag_engine.setup()
        # knowledge base will be dynamically built/used as we search/ingest
    return _rag_engine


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
    engine = get_rag_engine()
    if not getattr(engine, "retriever", None):
        return "错误：知识库未初始化。"

    # 从 session state 中读取 course_id 用于 RAG 隔离
    course_id = tool_context.state.get("course_id")
    if not course_id:
        return "错误：未提供 course_id，无法搜索知识库。"

    results: List[Document] = engine.retriever.hybrid_search(
        query, course_id=str(course_id)
    )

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
    将用户上传的文件处理并添加到该课程的知识库中。
    """
    engine = get_rag_engine()

    # 从 session state 中读取 course_id 用于 RAG 隔离
    course_id = tool_context.state.get("course_id")
    if not course_id:
        return "错误：未提供 course_id，无法添加到知识库。"

    try:
        engine.ingest_document(file_path, course_id=str(course_id))
        return f"文件 {file_path} 已成功处理并添加到课程知识库 (Course: {course_id})。"
    except Exception as e:
        return f"处理文件时出错: {str(e)}"
