from typing import Dict, List, Optional, Set
from langchain_core.vectorstores import VectorStore
from langchain_core.documents import Document
from pymilvus import Collection
from . import logger


class RetrievalOptimization:
    """
    基于 Milvus 原生混合检索（Dense + BM25 Sparse）的检索优化器。
    检索命中后，通过 parent_id 二次查询 Milvus 获取完整的 parent_content（整页文本），
    给 LLM 提供更完整的上下文。
    """

    def __init__(
        self,
        vector_store: VectorStore,
        chunks: Optional[List[Document]] = None,
        data_preparation=None,
    ):
        self.vector_store = vector_store
        # 获取底层的 Milvus Collection 引用，用于二次查询
        try:
            self.collection: Optional[Collection] = getattr(vector_store, "col", None)
        except Exception:
            self.collection = None

    def hybrid_search(
        self, query: str, top_k: int = 3, course_id: Optional[str] = None
    ) -> List[Document]:
        """
        混合检索（Milvus Dense + BM25 Sparse），按 course_id 过滤。
        检索到子 chunk 后，通过 parent_id 批量回溯整页文本。
        """
        search_kwargs: Dict = {"k": top_k * 3}
        if course_id:
            search_kwargs["expr"] = f"course_id == '{course_id}'"

        logger.info("Hybrid search: query='%s', kwargs=%s", query[:80], search_kwargs)

        try:
            results = self.vector_store.similarity_search(query, **search_kwargs)
        except Exception as e:
            logger.warning("Hybrid search failed (%s), trying dense-only.", e)
            try:
                # 降级：手动构建 search_kwargs 避免参数冲突
                results = self.vector_store.similarity_search(
                    query, k=top_k * 3, expr=search_kwargs.get("expr")
                )
            except Exception as e2:
                logger.error("Dense search also failed: %s", e2)
                return []

        if not results:
            return []

        # ── 批量获取父文档内容 ──────────────────────────────────────────────────
        parent_ids: Set[str] = {
            doc.metadata["parent_id"] for doc in results if "parent_id" in doc.metadata
        }

        parent_content_map: Dict[str, str] = {}
        if parent_ids and self.collection:
            try:
                # 批量查询这些 parent_id 对应的 parent_content
                # 注意：由于每个 chunk 都存了 parent_content，取每个 id 的第一个即可
                ids_str = ", ".join([f"'{pid}'" for pid in parent_ids])
                query_res = self.collection.query(
                    expr=f"parent_id in [{ids_str}]",
                    output_fields=["parent_id", "parent_content"],
                    limit=len(parent_ids),
                )
                for item in query_res:
                    pid = item.get("parent_id")
                    content = item.get("parent_content")
                    if pid and content:
                        parent_content_map[pid] = content
                logger.debug(
                    "Fetched %d parent contents from Milvus.", len(parent_content_map)
                )
            except Exception as e:
                logger.warning("Failed to fetch parent contents: %s", e)

        # ── 组装结果 ─────────────────────────────────────────────────────────
        seen_pids: Set[str] = set()
        final_docs: List[Document] = []

        for chunk in results:
            pid = chunk.metadata.get("parent_id")

            # 优先从批量查询的结果中获取 parent_content
            # 如果批量查询失败，再尝试从 chunk 元数据中找（兜底）
            p_content = parent_content_map.get(pid) or chunk.metadata.get(
                "parent_content"
            )

            if pid and p_content:
                if pid not in seen_pids:
                    # 组装父文档
                    new_meta = chunk.metadata.copy()
                    new_meta.pop("parent_content", None)
                    parent_doc = Document(page_content=p_content, metadata=new_meta)
                    final_docs.append(parent_doc)
                    seen_pids.add(pid)
            else:
                # 无父文档信息的 chunk 直接加入（如果还没在最终列表中）
                # 这里为了简单，直接加入去重后的逻辑
                cid = chunk.metadata.get("chunk_id", str(id(chunk)))
                if cid not in seen_pids:
                    final_docs.append(chunk)
                    seen_pids.add(cid)

        logger.info(
            "Returning %d unique results (mostly parent pages).", len(final_docs)
        )
        return final_docs[:top_k]
