from typing import Dict, Set, Optional, Any
from collections import Counter, defaultdict
from langchain_community.retrievers import BM25Retriever
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from typing import List

from litellm.llms.exa_ai import search
from . import logger

# Avoid circular import by using TYPE_CHECKING or simply implicit typing if strictly needed,
# but here we can just import the class for type hinting if Python < 3.11 handling is okay,
# or use Any to be safe against circular deps if DataPreparation imports this file.
# Given the previous context `rag_engine/data_preparation.py` does not seem to import this file, so we are likely safe.
# However, `main.py` imports both. Let's assume standard behavior.


class RetrievalOptimization:
    def __init__(
        self, vector_store: FAISS, chunks: List[Document], data_preparation: Any = None
    ):
        self.vector_store = vector_store
        self.chunks = chunks
        self.data_preparation = data_preparation
        self.parent_map: Dict[str, Document] = {}

        if self.data_preparation:
            self.parent_map = self.data_preparation.build_all_parents_docs_map()

        self.setup_retriever()

    def setup_retriever(self):
        """设置向量检索器和bm25检索器"""
        self.vector_retriever = self.vector_store.as_retriever(
            search_type="similarity", search_kwargs={"k": 5}
        )

        self.bm25_retriever = BM25Retriever.from_documents(self.chunks, k=5)

    def hybrid_search(self, query: str, top_k: int = 3) -> List[Document]:
        """混合检索 - 结合向量检索和BM25检索，使用RRF重排。

        如果提供了 data_preparation 且存在父文档映射，则返回包含完整上下文的父文档。
        """
        # 分别获取向量检索和BM25检索结果
        vector_docs: List[Document] = self.vector_retriever.invoke(query)
        bm25_docs: List[Document] = self.bm25_retriever.invoke(query)

        # 使用RRF重排
        # We retrieve more chunks initially to ensure we have enough coverage for parent documents
        reranked_chunks = self._rrf_rerank(vector_docs, bm25_docs, k=60)

        # 如果没有 data_preparation 或者 map 为空，回退到返回 chunks
        if not self.data_preparation or not self.parent_map:
            return reranked_chunks[:top_k]

        # 映射回父文档
        # We take top_k * 2 chunks to try to find the best top_k parent documents
        candidate_chunks = reranked_chunks[: top_k * 3]
        parent_docs = self.data_preparation.get_parent_documents_optimized(
            candidate_chunks, self.parent_map
        )

        return parent_docs[:top_k]

    def _rrf_rerank(
        self, vector_docs: List[Document], bm25_docs: List[Document], k: int = 60
    ) -> List[Document]:
        """使用 RRF 算法对两个检索结果进行重排。"""

        rrf_scores: Dict[int, float] = defaultdict(float)

        for rank, doc in enumerate(vector_docs):
            rrf_scores[id(doc)] += 1.0 / (k + rank + 1)
        for rank, doc in enumerate(bm25_docs):
            rrf_scores[id(doc)] += 1.0 / (k + rank + 1)

        # 构建 id -> Document 映射（后续按 score 排序）
        all_docs: Dict[int, Document] = {
            id(doc): doc for doc in vector_docs + bm25_docs
        }

        # 按分数排序，注意一些 doc 可能没有 score，使用 get 提供默认0.0
        sorted_items = sorted(
            all_docs.items(),
            key=lambda item: rrf_scores.get(item[0], 0.0),
            reverse=True,
        )

        reranked_docs: List[Document] = []
        for doc_id, doc in sorted_items:
            score = rrf_scores.get(doc_id, 0.0)
            doc.metadata["rrf_score"] = score

            reranked_docs.append(doc)
            logger.debug("Doc ID: %s, RRF Score: %s", doc_id, score)

        return reranked_docs
