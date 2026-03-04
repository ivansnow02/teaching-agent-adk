import os
import pickle
import threading
import hashlib

# Fix for OMP: Error #15: Initializing libomp.dylib, but found libomp.dylib already initialized.
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from typing import Optional
from langchain_core.documents.base import Document
from rag_engine.index_construction import IndexConstructor
from rag_engine.retrieval_optimization import RetrievalOptimization
from rag_engine.data_preparation import DataPreparation
from . import logger

_DEFAULT_INDEX_PATH = os.getenv("RAG_INDEX_PATH", "data/rag_index")
BM25_STATE_FILENAME = "bm25_state.pkl"


class RAGEngine:
    """
    RAG 引擎（Milvus + 持久化混合检索 + 父文档回溯）。
    - 启动时连接 Milvus，从 pkl 恢复 BM25 chunks 和父文档映射。
    - ingest_document() 使用 DataPreparation 切分出带 parent_id 的 chunks，
      向量存入 Milvus，BM25 + 父文档映射持久化到磁盘。
    - hybrid_search 在 RRF 重排后回溯父文档（整页），给 LLM 提供更完整的上下文。
    """

    def __init__(self) -> None:
        self.index_constructor: IndexConstructor | None = None
        self.retriever: RetrievalOptimization | None = None
        # 以文件为单位的 DataPreparation 实例（维护 chunks + parent_docs_map）
        self._dp: DataPreparation | None = None
        # 并发写保护
        self._lock = threading.RLock()

    @property
    def _state_path(self) -> str:
        index_path = os.getenv("RAG_INDEX_PATH", _DEFAULT_INDEX_PATH)
        return os.path.join(index_path, BM25_STATE_FILENAME)

    def _save_state(self) -> None:
        """将 BM25 chunks 和父文档映射序列化到磁盘。调用方必须持有 _lock。"""
        path = self._state_path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        state = {
            "chunks": self._dp.chunks if self._dp else [],
            "parents": self._dp.build_all_parents_docs_map() if self._dp else {},
            "documents": self._dp.documents if self._dp else [],
        }
        with open(path, "wb") as f:
            pickle.dump(state, f)
        n_chunks = len(state["chunks"])
        n_parents = len(state["parents"])
        logger.info(
            f"State persisted: {n_chunks} chunks, {n_parents} parent docs -> {path}"
        )

    def _load_state(self) -> bool:
        """从磁盘反序列化状态，成功返回 True。"""
        path = self._state_path
        if not os.path.exists(path):
            logger.info(f"No persisted state found at {path}.")
            return False
        try:
            with open(path, "rb") as f:
                state = pickle.load(f)
            # 恢复到 DataPreparation 实例
            self._dp = DataPreparation(data_path="")
            self._dp.chunks = state.get("chunks", [])
            self._dp.documents = state.get("documents", [])
            logger.info(
                f"Loaded state: {len(self._dp.chunks)} chunks, "
                f"{len(self._dp.documents)} parent docs from {path}."
            )
            return True
        except Exception as e:
            logger.warning(f"Failed to load state from {path}: {e}. Starting fresh.")
            return False

    def setup(self) -> None:
        """初始化 RAG 引擎：连接 Milvus + 恢复持久化状态（BM25 + 父文档映射）。"""
        logger.info(
            "Setting up RAG Engine (Milvus + persisted BM25 + parent doc mode)..."
        )

        self.index_constructor = IndexConstructor(
            model_name=os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-v4"),
            index_path=os.getenv("RAG_INDEX_PATH", _DEFAULT_INDEX_PATH),
        )
        logger.info(
            "IndexConstructor initialized with model: %s",
            self.index_constructor.model_name,
        )

        # 从磁盘恢复 BM25 + 父文档状态
        self._load_state()

        # 尝试连接已有 Milvus 集合
        vector_store = self.index_constructor.load_index()
        if vector_store:
            self.retriever = RetrievalOptimization(
                vector_store,
                chunks=self._dp.chunks if self._dp else [],
                data_preparation=self._dp,
            )
            n = len(self._dp.chunks) if self._dp else 0
            logger.info(
                f"RAGEngine ready: Milvus connected, BM25/parent loaded with {n} chunks."
            )
        else:
            self.retriever = None
            logger.info(
                "Milvus collection not found. Retriever will be initialized after first EmbedMaterial."
            )

    def ingest_document(
        self, file_path: str, course_id: str, source_name: Optional[str] = None
    ):
        """处理并索引单个文件（支持 http/https URL）。向量存入 Milvus；BM25 + 父文档映射持久化到磁盘。"""
        if not self.index_constructor:
            raise ValueError("RAG Engine is not initialized. Call setup() first.")

        logger.info(
            f"Ingesting document for course {course_id}: {file_path} (source: {source_name})"
        )

        # ── 0. 如果是 URL，先下载到本地临时文件 ─────────────────────────────────
        import tempfile
        import requests
        import urllib.parse

        local_path = file_path
        _tmp_file = None
        if file_path.startswith(("http://", "https://")):
            # 从 URL 推断文件扩展名
            url_path = urllib.parse.urlparse(file_path).path
            suffix = os.path.splitext(url_path)[1] or ".pdf"
            _tmp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            try:
                resp = requests.get(file_path, timeout=60, stream=True)
                resp.raise_for_status()
                for chunk in resp.iter_content(chunk_size=8192):
                    _tmp_file.write(chunk)
                _tmp_file.flush()
                local_path = _tmp_file.name
                logger.info(
                    f"Downloaded {file_path} -> {local_path} ({os.path.getsize(local_path)} bytes)"
                )
            except Exception as e:
                _tmp_file.close()
                os.unlink(_tmp_file.name)
                raise RuntimeError(f"Failed to download {file_path}: {e}") from e
            finally:
                _tmp_file.close()

        # ── 1. 加载文件（页级父文档，带 parent_id）──────────────────────────────
        tmp_dp = DataPreparation(data_path="")
        try:
            new_docs = tmp_dp.load_file(local_path)
        finally:
            # 下载的临时文件用完即删
            if _tmp_file is not None and os.path.exists(local_path):
                os.unlink(local_path)
                logger.debug(f"Deleted temp file: {local_path}")

        if not new_docs:
            logger.warning(f"No pages loaded from {file_path}. Skipping.")
            return None

        # 覆盖 source 为原始 URL 或提供的名称
        display_source = source_name or file_path
        for doc in new_docs:
            doc.metadata["source"] = display_source

        # ── 2. 切分为子 chunks（去重 + parent_id 保留）───────────────────────────
        chunks = tmp_dp.chunk_documents(chunk_size=800, chunk_overlap=100)
        if not chunks:
            logger.warning("Empty chunks after splitting. Skipping.")
            return None

        # 注入 course_id 到所有 chunks 和父文档
        for doc in new_docs:
            doc.metadata["course_id"] = course_id
        for chunk in chunks:
            chunk.metadata["course_id"] = course_id

        # ── 3. 向量化并存入 Milvus ────────────────────────────────────────────────
        vector_store = self.index_constructor.build_index(
            chunks, course_id=course_id, drop_old=False
        )
        if not vector_store:
            logger.warning("No vector store returned after ingestion.")
            return None

        # ── 4. 更新内存状态 + 持久化（加锁）─────────────────────────────────────
        with self._lock:
            if self._dp is None:
                self._dp = DataPreparation(data_path="")

            self._dp.documents.extend(new_docs)
            self._dp.chunks.extend(chunks)

            # 更新 parent_child_map
            for k, v in tmp_dp.parent_child_map.items():
                if k not in self._dp.parent_child_map:
                    self._dp.parent_child_map[k] = []
                self._dp.parent_child_map[k].extend(v)

            self._save_state()

            # 原子替换 retriever（使用当前完整 chunks + dp）
            self.retriever = RetrievalOptimization(
                vector_store,
                chunks=list(self._dp.chunks),
                data_preparation=self._dp,
            )

        logger.info(
            f"Ingested {len(chunks)} child chunks from {len(new_docs)} pages for course {course_id}. "
            f"Total: {len(self._dp.chunks)} chunks, {len(self._dp.documents)} parent docs."
        )
        return vector_store
