import textwrap
from src.rag_engine.indexing import get_index
from src.rag_engine.settings import init_settings


def get_query_engine():
    """
    获取查询引擎，配置为混合向量检索和全文检索。

    Args:
        index: LlamaIndex 索引对象。

    Returns:
        QueryEngine: 配置好的查询引擎。
    """
    init_settings()
    index = get_index()
    query_engine = index.as_query_engine(
        vector_store_query_mode="default", similarity_top_k=5
    )
    return query_engine
