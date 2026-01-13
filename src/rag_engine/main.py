import os

# Fix for OMP: Error #15: Initializing libomp.dylib, but found libomp.dylib already initialized.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from langchain_community.vectorstores import FAISS
from langchain_core.documents.base import Document
from rag_engine.data_preparation import DataPreparation
from rag_engine.index_construction import IndexConstructor
from rag_engine.retrieval_optimization import RetrievalOptimization
from . import logger


class RAGEngine:
    def __init__(self) -> None:
        self.data_path: str
        env_path = os.getenv("RAG_DATA_PATH")
        if not env_path:
            logger.warning("RAG_DATA_PATH is not set. Using default './data'.")
            self.data_path = "./data"
        else:
            self.data_path = env_path

        self.data_preparation: DataPreparation | None = None
        self.index_constructor: IndexConstructor | None = None
        self.retrieval_optimization: RetrievalOptimization | None = None

    def setup(self) -> None:
        """初始化 RAG 引擎的各个组件"""
        logger.info("Setting up RAG Engine components...")

        self.data_preparation = DataPreparation(self.data_path)
        logger.info("DataPreparation initialized with data path: %s", self.data_path)

        self.index_constructor = IndexConstructor(
            model_name=os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-v4"),
            index_path=os.getenv("RAG_INDEX_PATH", "data/rag_index"),
        )
        logger.info(
            "IndexConstructor initialized with model: %s, index path: %s",
            self.index_constructor.model_name,
            self.index_constructor.index_path,
        )

    def build_knowledge_base(self) -> None:
        """构建知识库索引"""
        logger.info("Building knowledge base...")
        if not self.data_preparation or not self.index_constructor:
            logger.error("RAG Engine components are not properly initialized.")
            raise ValueError("RAG Engine components are not properly initialized.")
        vector_store: FAISS = self.index_constructor.load_index()

        if not vector_store:
            self.data_preparation.load_data()
            chunks: list[Document] = self.data_preparation.chunk_documents()
            vector_store = self.index_constructor.build_index(chunks)
            self.index_constructor.save_index()
            logger.info("Knowledge base index built and saved.")
        else:
            logger.info("Knowledge base index loaded from disk.")
            self.data_preparation.load_data()
            chunks: list[Document] = self.data_preparation.chunk_documents()

        self.retriever = RetrievalOptimization(
            vector_store, chunks, self.data_preparation
        )
        logger.info("RetrievalOptimization initialized.")
