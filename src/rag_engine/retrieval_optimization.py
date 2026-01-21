import os
from typing import Dict, Any, List
from pymilvus import Collection, AnnSearchRequest, RRFRanker
from milvus_model.hybrid import BGEM3EmbeddingFunction
from langchain_core.documents import Document
from . import logger


class RetrievalOptimization:
    """负责执行检索优化，包括混合检索（Hybrid Search）和重排序"""

    def __init__(
        self,
        vector_store: Collection,
        data_preparation: Any = None,
    ):
        self.collection = vector_store
        self.data_preparation = data_preparation
        self.parent_map: Dict[str, Document] = {}

        if self.data_preparation:
            self.parent_map = self.data_preparation.build_all_parents_docs_map()

        self.setup_retriever()

    def setup_retriever(self, cache_dir: str | None = None):
        """初始化用于查询编码的 Embedding 模型"""
        logger.info("Initializing BGE-M3 model for query encoding...")
        # 如果未提供 cache_dir，尝试从环境变量获取
        if not cache_dir:
            hf_home = os.getenv("HF_HOME", "data/models/huggingface")
            cache_dir = os.path.abspath(hf_home)

        logger.info(f"RetrievalOptimization using cache_dir: {cache_dir}")
        self.ef = BGEM3EmbeddingFunction(
            use_fp16=False, device="cpu", cache_dir=cache_dir
        )

    def hybrid_search(
        self, query: str, top_k: int = 3, user_id: str | None = None
    ) -> List[Document]:
        """执行 Milvus 服务端混合检索 (Dense + Sparse)"""

        # 1. 编码查询
        embeddings = self.ef.encode_queries([query])
        dense_vec = embeddings["dense"][0]

        # 转换稀疏向量 (scipy csr/coo) 为 Milvus 字典格式
        row = embeddings["sparse"][0]
        if hasattr(row, "tocsr"):
            row = row.tocsr()
        sparse_dict = {int(k): float(v) for k, v in zip(row.indices, row.data)}

        # 2. 构建搜索请求
        # 过滤表达式
        expr = f"user_id == '{user_id}'" if user_id else ""
        if user_id == "system":
            # 允许 system 用户查看所有，或者明确指定 system 数据?
            # 这里假设 system 也是普通用户 ID
            pass

        # 稠密向量请求 (Dense)
        dense_req = AnnSearchRequest(
            data=[dense_vec],
            anns_field="dense_vector",
            param={"metric_type": "COSINE", "params": {"nprobe": 10}},
            limit=top_k * 2,  # 获取更多候选用于重排序
            expr=expr,
        )

        # 稀疏向量请求 (Sparse)
        sparse_req = AnnSearchRequest(
            data=[sparse_dict],
            anns_field="sparse_vector",
            param={"metric_type": "IP", "params": {"drop_ratio_search": 0.2}},
            limit=top_k * 2,
            expr=expr,
        )

        # 3. 执行混合检索
        logger.info(f"Executing hybrid search for query: '{query}' with filter: {expr}")
        try:
            res = self.collection.hybrid_search(
                [dense_req, sparse_req],
                rerank=RRFRanker(),
                limit=top_k * 2,
                output_fields=["content", "metadata"],
            )
        except Exception as e:
            logger.error(f"Hybrid search failed: {e}")
            return []

        # 4. 解析结果
        if not res or not res[0]:
            return []

        hits = res[0]
        result_chunks = []

        for hit in hits:
            # 兼容不同 SDK 版本的内容获取方式
            content = hit.entity.get("content")
            meta = hit.entity.get("metadata")

            # 注入 RRF 分数
            meta["rrf_score"] = hit.score

            doc = Document(page_content=content, metadata=meta)
            result_chunks.append(doc)

        logger.info(f"Hybrid search returned {len(result_chunks)} chunks.")

        # 5. 映射回父文档 (如果可用)
        # 这是一种"小到大"的检索策略：通过 Chunk 命中找到其父文档并返回
        if not self.data_preparation or not self.parent_map:
            return result_chunks[:top_k]

        # 从候选中聚合父文档
        candidate_chunks = result_chunks[: top_k * 3]
        parent_docs = self.data_preparation.get_parent_documents_optimized(
            candidate_chunks, self.parent_map
        )

        return parent_docs[:top_k]
