import os

# Fix for OMP: Error #15: Initializing libomp.dylib, but found libomp.dylib already initialized.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from typing import Optional
from langchain_core.vectorstores import VectorStore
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
        vector_store: Optional[VectorStore] = self.index_constructor.load_index()

        if not vector_store:
            self.data_preparation.load_data()
            chunks: list[Document] = self.data_preparation.chunk_documents()
            # Ensure user_id is set on chunks for BM25 filtering
            for chunk in chunks:
                chunk.metadata["user_id"] = "system"
            # Initial build: drop_old=True to set up Partition Key schema if needed
            vector_store = self.index_constructor.build_index(
                chunks, user_id="system", drop_old=True
            )
            self.index_constructor.save_index()
            logger.info("Knowledge base index built and saved.")
        else:
            logger.info("Knowledge base index loaded from disk.")
            self.data_preparation.load_data()
            chunks: list[Document] = self.data_preparation.chunk_documents()
            # Ensure user_id is set on chunks for BM25 filtering
            for chunk in chunks:
                chunk.metadata["user_id"] = "system"

        self.retriever = RetrievalOptimization(
            vector_store, chunks, self.data_preparation
        )
        logger.info("RetrievalOptimization initialized.")

    def ingest_document(
        self, file_path: str, user_id: str, source_name: Optional[str] = None
    ):
        """处理并索引单个文件，支持多用户隔离"""
        if not self.data_preparation or not self.index_constructor:
            logger.error("RAG Engine components are not properly initialized.")
            raise ValueError("RAG Engine components are not properly initialized.")

        logger.info(
            f"Ingesting document for user {user_id}: {file_path} (source: {source_name})"
        )

        # 1. Load the specific file
        new_docs = self.data_preparation.load_file(file_path)

        # 2. Chunk these specific documents
        old_docs = self.data_preparation.documents
        self.data_preparation.documents = new_docs
        chunks = self.data_preparation.chunk_documents()
        self.data_preparation.documents = old_docs  # Restore

        # Override source name if provided
        if source_name:
            for doc in new_docs:
                doc.metadata["source"] = source_name
            for chunk in chunks:
                chunk.metadata["source"] = source_name

        # Ensure user_id is set in metadata for all chunks (critical for BM25 filtering)
        for chunk in chunks:
            chunk.metadata["user_id"] = user_id

        # 3. Index the chunks into Milvus with user_id partitioning
        # drop_old=False to append data
        vector_store = self.index_constructor.build_index(
            chunks, user_id=user_id, drop_old=False
        )

        # 4. Update the retriever if it exists to include the new chunks
        if hasattr(self, "retriever") and self.retriever:
            self.retriever.chunks.extend(chunks)
            # Update parent map with new parent documents
            self.retriever.parent_map = (
                self.data_preparation.build_all_parents_docs_map()
            )
            # Re-setup retriever to update BM25 index with new chunks
            self.retriever.setup_retriever()

        logger.info(f"Successfully ingested and indexed {len(chunks)} chunks.")
        return vector_store

    def list_documents(self, user_id: str) -> list[dict]:
        """List documents for a specific user from Milvus."""
        if not self.index_constructor:
            return []

        # Load index to ensure connection
        vector_store = self.index_constructor.load_index()
        if not vector_store:
            return []

        # We need to query Milvus directly for metadata
        # Assuming we can access the underlying collection
        # Python SDK standard query
        try:
            # Reconstruct collection name based on index_constructor logic or default
            collection_name = "teaching_agent_docs"
            from pymilvus import Collection

            collection = Collection(collection_name)

            # Simple query to list distinct sources
            expr = f"user_id == '{user_id}'"
            # Increased limit to ensure we see all document chunks (limit 100 was too small)
            results = collection.query(
                expr, output_fields=["source", "page", "total_pages"], limit=10000
            )

            # Aggregate by source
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
            logger.error(f"Error listing documents: {e}")
            return []

    def delete_document(self, doc_source: str, user_id: str) -> bool:
        """Delete a document by its source path for a specific user."""
        if not self.index_constructor:
            return False

        try:
            collection_name = "teaching_agent_docs"
            from pymilvus import Collection

            collection = Collection(collection_name)

            # Use 'source' metadata to identify the document chunks
            # Escaping might be needed for the source path
            expr = f"user_id == '{user_id}' && source == '{doc_source}'"
            collection.delete(expr)
            logger.info(f"Deleted document {doc_source} for user {user_id}")

            # Also remove from memory chunks if using BM25
            if self.retriever:
                self.retriever.chunks = [
                    c
                    for c in self.retriever.chunks
                    if not (
                        c.metadata.get("source") == doc_source
                        and c.metadata.get("user_id") == user_id
                    )
                ]
                self.retriever.setup_retriever()

            return True
        except Exception as e:
            logger.error(f"Error deleting document: {e}")
            return False

    def reset_knowledge_base(self):
        """完全重置知识库，删除所有索引数据 (Milvus) 和本地内存数据。"""
        logger.warning("Resetting knowledge base...")

        # 1. Clear Milvus collection
        if self.index_constructor:
            try:
                from pymilvus import utility, connections

                milvus_host = os.getenv("MILVUS_HOST", "localhost")
                milvus_port = os.getenv("MILVUS_PORT", "19530")
                connections.connect(
                    alias="default", host=milvus_host, port=int(milvus_port)
                )

                if utility.has_collection("teaching_agent_docs"):
                    utility.drop_collection("teaching_agent_docs")
                    logger.info("Milvus collection 'teaching_agent_docs' dropped.")
            except Exception as e:
                logger.error(f"Error dropping Milvus collection: {e}")

        # 2. Clear local data preparation state
        if self.data_preparation:
            self.data_preparation.documents = []
            self.segments = []

        # 3. Re-initialize
        self.retriever = None
        self.setup()
        try:
            self.build_knowledge_base()
        except Exception as e:
            logger.error(f"Error during re-initialization after reset: {e}")
            logger.info(
                "Knowledge base collection was dropped, but initial load failed."
            )
        logger.info("Knowledge base reset and re-initialized (empty).")
        return True
