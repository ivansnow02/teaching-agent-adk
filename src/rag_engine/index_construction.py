import os
from pathlib import Path
from typing import List
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_community.vectorstores import FAISS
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

    def build_index(self, chunks: List[Document]) -> FAISS:
        """基于文档 chunks 构建向量索引"""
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

        texts = [chunk.page_content for chunk in valid_chunks]
        metadatas = [chunk.metadata for chunk in valid_chunks]
        self.vector_store: FAISS = FAISS.from_texts(
            texts, self.embedding, metadatas=metadatas
        )

        return self.vector_store

    def save_index(self):
        """保存向量索引到指定路径"""
        if not hasattr(self, "vector_store"):
            logger.error("Vector store is not initialized. Cannot save index.")
            raise ValueError("Vector store is not initialized. Cannot save index.")
        self.vector_store.save_local(self.index_path)

    def load_index(self) -> FAISS | None:
        """从指定路径加载向量索引"""
        if not self.embedding:
            logger.error("Embedding model is not initialized. Cannot load index.")
            raise ValueError("Embedding model is not initialized. Cannot load index.")

        if not Path(self.index_path).exists():
            logger.info("Index path does not exist. Will return None to trigger build.")
            return None

        # Check if essential files exist
        if not (Path(self.index_path) / "index.faiss").exists():
            logger.info("Index file missing. Will return None to trigger build.")
            return None

        try:
            self.vector_store = FAISS.load_local(
                self.index_path, self.embedding, allow_dangerous_deserialization=True
            )
            return self.vector_store
        except RuntimeError as e:
            logger.error(f"Failed to load index: {e}")
            return None
