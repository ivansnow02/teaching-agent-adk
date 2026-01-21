import os

# 修复 OMP 错误: Initializing libomp.dylib, but found libomp.dylib already initialized.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from typing import Optional, List
from pymilvus import Collection
from langchain_core.documents.base import Document
from rag_engine.data_preparation import DataPreparation
from rag_engine.index_construction import IndexConstructor
from rag_engine.retrieval_optimization import RetrievalOptimization
from . import logger


class RAGEngine:
    """RAG 引擎主类，负责协调数据准备、索引构建和检索优化"""

    def __init__(self) -> None:
        self.data_path: str = "./data"  # 仅作为占位
        self.data_preparation: DataPreparation | None = None
        self.index_constructor: IndexConstructor | None = None
        self.retriever: RetrievalOptimization | None = None

    def setup(self) -> None:
        """初始化 RAG 引擎的各个组件"""
        logger.info("正在初始化 RAG 引擎组件...")

        self.data_preparation = DataPreparation(self.data_path)
        self.index_constructor = IndexConstructor()
        logger.info("RAG 引擎组件已初始化。")

    def build_knowledge_base(self) -> None:
        """从 Milvus 加载现有索引"""
        logger.info("正在连接知识库...")
        if not self.data_preparation or not self.index_constructor:
            logger.error("RAG 引擎组件未正确初始化。")
            raise ValueError("RAG 引擎组件未正确初始化。")

        # 尝试加载现有索引 (Milvus 是持久化的，不需要本地文件)
        collection: Optional[Collection] = self.index_constructor.load_index()

        if collection:
            logger.info("成功从 Milvus 加载现有索引。")
            # 初始化检索器
            self.retriever = RetrievalOptimization(collection, self.data_preparation)
            logger.info("检索优化器 (RetrievalOptimization) 已初始化。")
        else:
            logger.info("Milvus 中尚无现有集合。等待文档上传...")

    def ingest_document(
        self, file_path: str, user_id: str, source_name: Optional[str] = None
    ):
        """处理并索引单个文件，支持多用户隔离。不执行本地永久存储。"""
        if not self.data_preparation or not self.index_constructor:
            logger.error("RAG 引擎组件未正确初始化。")
            raise ValueError("RAG 引擎组件未正确初始化。")

        logger.info(f"正在为用户 {user_id} 索引文档: {source_name or file_path}")

        # 1. 加载特定文件 (传入 source_name 用于生成稳定哈希)
        new_docs = self.data_preparation.load_file(
            file_path, source_identifier=source_name
        )

        # 2. 切分这些特定文档
        chunks = self.data_preparation.chunk_documents(documents=new_docs)

        # 覆盖元数据
        if source_name:
            for chunk in chunks:
                chunk.metadata["source"] = source_name

        # 确保 user_id 正确设置
        for chunk in chunks:
            chunk.metadata["user_id"] = user_id

        # 3. 插入到 Milvus
        collection = self.index_constructor.build_index(
            chunks, user_id=user_id, drop_old=False
        )

        # 4. 更新检索器状态
        if not self.retriever or self.retriever.collection is None:
            self.retriever = RetrievalOptimization(collection, self.data_preparation)

        # 更新 parent_map 以便即时查询
        self.retriever.parent_map = self.data_preparation.build_all_parents_docs_map()

        logger.info(f"成功索引了 {len(chunks)} 个块。")
        return collection

    def list_documents(self, user_id: str) -> List[dict]:
        """列出指定用户的所有文档 (从 Milvus 元数据查询)"""
        if not self.index_constructor:
            return []

        collection = self.index_constructor.load_index()
        if not collection:
            return []

        try:
            expr = f"user_id == '{user_id}'"
            results = collection.query(
                expr, output_fields=["source", "page", "total_pages"], limit=10000
            )

            docs_map = {}
            for res in results:
                source = res.get("source")
                if source:
                    if source not in docs_map:
                        docs_map[source] = {
                            "source": source,
                            "chunks": 0,
                            "total_pages": res.get("total_pages", 0),
                        }
                    docs_map[source]["chunks"] += 1

            return list(docs_map.values())
        except Exception as e:
            logger.error(f"列出文档时出错: {e}")
            return []

    def delete_document(self, doc_source: str, user_id: str) -> bool:
        """从 Milvus 中删除指定用户的文档"""
        if not self.index_constructor:
            return False

        try:
            from pymilvus import Collection

            collection = Collection("teaching_agent_docs")
            expr = f"user_id == '{user_id}' && source == '{doc_source}'"
            collection.delete(expr)
            logger.info(f"已为用户 {user_id} 删除文档 {doc_source}")
            return True
        except Exception as e:
            logger.error(f"删除文档时出错: {e}")
            return False

    def reset_knowledge_base(self):
        """完全重置知识库 (删除 Milvus 集合并清除内存)"""
        logger.warning("正在重置知识库...")

        if self.index_constructor:
            try:
                from pymilvus import utility

                self.index_constructor._connect_milvus()
                if utility.has_collection("teaching_agent_docs"):
                    utility.drop_collection("teaching_agent_docs")
                    logger.info("Milvus 集合已删除。")
            except Exception as e:
                logger.error(f"删除 Milvus 集合时出错: {e}")

        if self.data_preparation:
            self.data_preparation.documents = []
            self.data_preparation.chunks = []
            self.data_preparation.parent_child_map = {}

        self.retriever = None
        self.setup()
        logger.info("知识库已重置且内存已清空。")
        return True
