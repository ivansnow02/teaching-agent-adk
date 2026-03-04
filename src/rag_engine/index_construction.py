import os
from typing import List, Optional
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_milvus import Milvus, BM25BuiltInFunction
from langchain_core.documents import Document
from . import logger


class IndexConstructor:
    """
    负责构建和加载 Milvus 混合检索索引（Dense + Milvus 内置 BM25）。
    使用 langchain-milvus 的 BM25BuiltInFunction 在服务端自动生成稀疏向量。
    """

    def __init__(self, model_name: str, index_path: str):
        self.model_name = model_name
        self.index_path = index_path
        self.vector_store: Optional[Milvus] = None
        self.embedding = DashScopeEmbeddings(model=self.model_name)
        # 稀疏向量字段名默认为 sparse_vector
        self.bm25_fn = BM25BuiltInFunction(
            input_field_names="text",
            output_field_names="sparse_vector",
        )
        logger.info(
            "IndexConstructor initialized with model: %s (Hybrid Search enabled)",
            self.model_name,
        )

    def _get_connection_args(self) -> dict:
        return {
            "host": os.getenv("MILVUS_HOST", "localhost"),
            "port": os.getenv("MILVUS_PORT", "19530"),
        }

    def _common_kwargs(self, drop_old: bool = False) -> dict:
        """返回构建和加载索引通用的参数"""
        return dict(
            connection_args=self._get_connection_args(),
            collection_name="teaching_agent_docs",
            drop_old=drop_old,
            partition_key_field="course_id",
            enable_dynamic_field=True,
            # 启用混合检索只需传入 builtin_function
            # 默认字段名: text='text', dense='vector', sparse='sparse_vector'
            builtin_function=self.bm25_fn,
        )

    def build_index(
        self,
        chunks: List[Document],
        course_id: str = "system",
        drop_old: bool = False,
    ) -> Optional[Milvus]:
        """
        构建混合检索索引。
        """
        if not chunks:
            logger.warning("Chunks list is empty. Skipping index construction.")
            return None

        # 补全元数据默认值，避免 Milvus Schema 不匹配（如果启用了非动态模式）
        fields_defaults = {
            "moddate": "",
            "creationdate": "",
            "creator": "",
            "producer": "",
            "trapped": "",
            "total_pages": 0,
            "page": 0,
            "page_label": "",
            "title": "",
            "author": "",
        }

        texts, metadatas = [], []
        for chunk in chunks:
            content = chunk.page_content
            if not (isinstance(content, str) and content.strip()):
                continue
            texts.append(content)
            meta = chunk.metadata.copy()
            meta["course_id"] = course_id
            for field, default in fields_defaults.items():
                meta.setdefault(field, default)
            metadatas.append(meta)

        if not texts:
            logger.warning("No valid texts after filtering. Skipping.")
            return None

        try:
            self.vector_store = Milvus.from_texts(
                texts,
                self.embedding,
                metadatas=metadatas,
                **self._common_kwargs(drop_old=drop_old),
            )
            logger.info(
                "Built hybrid index: %d chunks for course '%s'.", len(texts), course_id
            )
        except Exception as e:
            logger.warning(
                "Hybrid index build failed (%s). Falling back to dense-only.", e
            )
            # 兜底：尝试不带 builtin_function 重新构建
            self.vector_store = Milvus.from_texts(
                texts,
                self.embedding,
                metadatas=metadatas,
                connection_args=self._get_connection_args(),
                collection_name="teaching_agent_docs",
                drop_old=drop_old,
                partition_key_field="course_id",
                enable_dynamic_field=True,
            )

        return self.vector_store

    def load_index(self) -> Optional[Milvus]:
        """加载已有的 Milvus 集合"""
        from pymilvus import utility, connections

        conn_args = self._get_connection_args()
        try:
            connections.connect(alias="default", **conn_args)
            if not utility.has_collection("teaching_agent_docs"):
                return None

            try:
                self.vector_store = Milvus(
                    embedding_function=self.embedding,
                    **self._common_kwargs(drop_old=False),
                )
                logger.info("Loaded collection with hybrid search mode.")
            except Exception as e:
                logger.warning(
                    "Hybrid load failed (%s). Falling back to dense-only.", e
                )
                self.vector_store = Milvus(
                    embedding_function=self.embedding,
                    connection_args=conn_args,
                    collection_name="teaching_agent_docs",
                )

            return self.vector_store
        except Exception as e:
            logger.error("Failed to connect to Milvus: %s", e)
            return None

    def save_index(self):
        pass
