from typing import Dict, Any, List
from collections import defaultdict
from langchain_community.retrievers import BM25Retriever
from langchain_core.vectorstores import VectorStore
from langchain_core.documents import Document
from . import logger
import jieba

# Avoid circular import by using TYPE_CHECKING or simply implicit typing if strictly needed,
# but here we can just import the class for type hinting if Python < 3.11 handling is okay,
# or use Any to be safe against circular deps if DataPreparation imports this file.
# Given the previous context `rag_engine/data_preparation.py` does not seem to import this file, so we are likely safe.
# However, `main.py` imports both. Let's assume standard behavior.


class RetrievalOptimization:
    def __init__(
        self,
        vector_store: VectorStore,
        chunks: List[Document],
        data_preparation: Any = None,
    ):
        self.vector_store = vector_store
        self.chunks = chunks
        self.data_preparation = data_preparation
        self.parent_map: Dict[str, Document] = {}

        if self.data_preparation:
            self.parent_map = self.data_preparation.build_all_parents_docs_map()

        self.setup_retriever()

    def _multilingual_tokenizer(self, text: str):
        # 归一化：转小写，去除多余空格
        text = text.lower()
        # 使用 jieba 分词（支持中英文混合）
        return list(jieba.cut(text))

    def setup_retriever(self):
        """设置向量检索器和bm25检索器（chunks 为空时跳过 BM25）"""
        self.vector_retriever = self.vector_store.as_retriever(
            search_type="similarity", search_kwargs={"k": 5}
        )

        if self.chunks:
            # Use custom tokenizer for BM25 to support Chinese
            self.bm25_retriever = BM25Retriever.from_documents(
                self.chunks, k=5, preprocess_func=self._multilingual_tokenizer
            )
        else:
            self.bm25_retriever = None
            logger.info("BM25 retriever skipped (no in-memory chunks).")

    def hybrid_search(
        self, query: str, top_k: int = 3, course_id: str | None = None
    ) -> List[Document]:
        """混合检索 - 结合向量检索和BM25检索，使用RRF重排。

        如果提供了 course_id，则应用过滤以实现课程级数据隔离。
        """
        # 分别获取向量检索和BM25检索结果
        search_kwargs = {}
        if course_id:
            search_kwargs["expr"] = f"course_id == '{course_id}'"

        # Use vector_store directly to ensure kwargs are passed correctly to Milvus
        logger.info(f"Querying Milvus with: query='{query}', kwargs={search_kwargs}")
        vector_docs: List[Document] = self.vector_store.similarity_search(
            query, k=5, **search_kwargs
        )
        logger.info(f"Milvus returned {len(vector_docs)} documents.")
        for idx, doc in enumerate(vector_docs):
            logger.info(f"Vector Result {idx}: {doc.metadata}")

        bm25_docs: List[Document] = []
        if self.bm25_retriever:
            bm25_docs = self.bm25_retriever.invoke(query)
            logger.info(f"BM25 returned {len(bm25_docs)} documents before filtering.")
            # 对 BM25 结果进行后过滤以确保隔离
            if course_id:
                bm25_docs = [
                    doc
                    for doc in bm25_docs
                    if doc.metadata.get("course_id") == course_id
                ]
            logger.info(
                f"BM25 returned {len(bm25_docs)} documents after filtering for course_id='{course_id}'."
            )
        else:
            logger.info(
                "BM25 skipped (no in-memory chunks), using vector results only."
            )

        # 使用RRF重排
        # We retrieve more chunks initially to ensure we have enough coverage for parent documents
        reranked_chunks = self._rrf_rerank(vector_docs, bm25_docs, k=60)

        # 如果没有 data_preparation 或者 map 为空，回退到返回 chunks
        if not self.data_preparation or not self.parent_map:
            return reranked_chunks[:top_k]

        # 映射回父文档
        # We take top_k * 3 chunks to try to find the best top_k parent documents
        candidate_chunks = reranked_chunks[: top_k * 3]
        parent_docs = self.data_preparation.get_parent_documents_optimized(
            candidate_chunks, self.parent_map
        )

        return parent_docs[:top_k]

    def _rrf_rerank(
        self, vector_docs: List[Document], bm25_docs: List[Document], k: int = 60
    ) -> List[Document]:
        """使用 RRF 算法对两个检索结果进行重排，支持 chunk_id 合并。"""

        rrf_scores: Dict[str, float] = defaultdict(float)
        all_docs_by_id: Dict[str, Document] = {}

        def get_doc_id(doc: Document) -> str:
            # Prefer chunk_id from metadata, fallback to content hash
            return doc.metadata.get("chunk_id") or str(hash(doc.page_content))

        for rank, doc in enumerate(vector_docs):
            doc_id = get_doc_id(doc)
            rrf_scores[doc_id] += 1.0 / (k + rank + 1)
            all_docs_by_id[doc_id] = doc

        for rank, doc in enumerate(bm25_docs):
            doc_id = get_doc_id(doc)
            rrf_scores[doc_id] += 1.0 / (k + rank + 1)
            if doc_id not in all_docs_by_id:
                all_docs_by_id[doc_id] = doc

        # 按分数排序
        sorted_ids = sorted(
            all_docs_by_id.keys(),
            key=lambda did: rrf_scores[did],
            reverse=True,
        )

        reranked_docs: List[Document] = []
        for doc_id in sorted_ids:
            doc = all_docs_by_id[doc_id]
            score = rrf_scores[doc_id]
            doc.metadata["rrf_score"] = score
            reranked_docs.append(doc)
            logger.debug("Doc ID: %s, RRF Score: %s", doc_id, score)

        return reranked_docs
