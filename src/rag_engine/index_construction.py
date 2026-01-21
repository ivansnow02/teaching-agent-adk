import os
from typing import List
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_milvus import Milvus
from langchain_core.documents import Document
from . import logger


class IndexConstructor:
    def __init__(self, model_name: str, index_path: str):
        self.model_name = model_name
        self.index_path = index_path
        self.setup_embedding()

    def setup_embedding(self):
        """初始化嵌入模型"""
        self.embedding = DashScopeEmbeddings(
            model=self.model_name,
        )

    def build_index(
        self,
        chunks: List[Document],
        user_id: str = "system",
        drop_old: bool = False,
    ) -> Milvus:
        """基于文档 chunks 构建向量索引，支持多用户隔离 (Partition Key)"""
        if not chunks:
            logger.error("Chunks list is empty. Cannot build index.")
            raise ValueError("Chunks list is empty. Cannot build index.")

        # Filter out chunks with empty or invalid content
        valid_chunks = []
        for chunk in chunks:
            if isinstance(chunk.page_content, str) and chunk.page_content.strip():
                valid_chunks.append(chunk)
            else:
                logger.warning(
                    f"Skipping chunk with empty or invalid content: {chunk.metadata}"
                )

        if not valid_chunks:
            logger.error("No valid chunks after filtering. Cannot build index.")
            raise ValueError("No valid chunks after filtering. Cannot build index.")

        if len(valid_chunks) != len(chunks):
            logger.info(
                f"Filtered {len(chunks) - len(valid_chunks)} invalid chunks. Proceeding with {len(valid_chunks)} chunks."
            )

        texts = []
        metadatas = []

        # Mandatory fields that might have been inferred from early PDF uploads
        mandatory_fields = {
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

        for chunk in valid_chunks:
            texts.append(chunk.page_content)
            # Ensure user_id is in metadata for partitioning
            meta = chunk.metadata.copy()
            meta["user_id"] = user_id

            # Fill in mandatory fields with defaults if missing to satisfy Milvus schema
            for field, default in mandatory_fields.items():
                if field not in meta:
                    meta[field] = default

            metadatas.append(meta)

        milvus_host = os.getenv("MILVUS_HOST", "localhost")
        milvus_port = os.getenv("MILVUS_PORT", "19530")
        connection_args = {"host": milvus_host, "port": milvus_port}

        self.vector_store = Milvus.from_texts(
            texts,
            self.embedding,
            metadatas=metadatas,
            connection_args=connection_args,
            collection_name="teaching_agent_docs",
            drop_old=drop_old,
            partition_key_field="user_id",  # Enable Milvus Partition Key
            enable_dynamic_field=True,  # Allow for flexible metadata
        )

        return self.vector_store

    def save_index(self):
        """Milvus 索引是在构建时自动持久化的，此处仅记录日志"""
        if not hasattr(self, "vector_store"):
            logger.error("Vector store is not initialized.")
            raise ValueError("Vector store is not initialized.")
        logger.info("Milvus collection is persistent on the server.")

    def load_index(self) -> Milvus | None:
        """连接到指定的 Milvus 集合"""
        if not self.embedding:
            logger.error("Embedding model is not initialized. Cannot load index.")
            raise ValueError("Embedding model is not initialized. Cannot load index.")

        milvus_host = os.getenv("MILVUS_HOST", "localhost")
        milvus_port = os.getenv("MILVUS_PORT", "19530")
        connection_args = {"host": milvus_host, "port": milvus_port}

        from pymilvus import utility, connections

        try:
            connections.connect(
                alias="default", host=milvus_host, port=int(milvus_port)
            )
            if not utility.has_collection("teaching_agent_docs"):
                logger.info("Collection 'teaching_agent_docs' does not exist.")
                return None

            self.vector_store = Milvus(
                embedding_function=self.embedding,
                connection_args=connection_args,
                collection_name="teaching_agent_docs",
            )
            return self.vector_store
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            return None
