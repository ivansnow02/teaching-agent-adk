import os
import urllib.parse
import tempfile
import requests
from typing import Optional

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from rag_engine.index_construction import IndexConstructor
from rag_engine.retrieval_optimization import RetrievalOptimization
from rag_engine.data_preparation import DataPreparation
from . import logger

_DEFAULT_INDEX_PATH = os.getenv("RAG_INDEX_PATH", "data/rag_index")


class RAGEngine:
    """
    RAG 引擎（Milvus 原生混合检索 - 零本地状态版本）。
    """

    def __init__(self) -> None:
        self.index_constructor: Optional[IndexConstructor] = None
        self.retriever: Optional[RetrievalOptimization] = None

    def setup(self) -> None:
        """初始化 RAG 引擎：连接 Milvus。"""
        logger.info("Setting up RAG Engine (Milvus native hybrid search mode)...")

        self.index_constructor = IndexConstructor(
            model_name=os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-v4"),
            index_path=os.getenv("RAG_INDEX_PATH", _DEFAULT_INDEX_PATH),
        )

        vector_store = self.index_constructor.load_index()
        if vector_store:
            self.retriever = RetrievalOptimization(vector_store)
            logger.info("RAGEngine ready: Milvus connected with hybrid search.")
        else:
            self.retriever = None
            logger.info(
                "Milvus collection not found. Retriever will be initialized after first EmbedMaterial."
            )

    def ingest_document(
        self,
        file_path: str,
        course_id: str,
        source_name: Optional[str] = None,
    ):
        """
        处理并索引单个文件（支持 http/https URL）。
        流程：下载 → 加载 → 切块(并注入 parent_content) → 索引。
        """
        if not self.index_constructor:
            raise ValueError("RAG Engine is not initialized. Call setup() first.")

        # ── 0. URL 下载到临时文件 ─────────────────────────────────────────────
        local_path = file_path
        _tmp_path: Optional[str] = None

        if file_path.startswith(("http://", "https://")):
            url_path = urllib.parse.urlparse(file_path).path
            suffix = os.path.splitext(url_path)[1] or ".pdf"
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                _tmp_path = tmp.name

            try:
                resp = requests.get(file_path, timeout=60, stream=True)
                resp.raise_for_status()
                with open(_tmp_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                local_path = _tmp_path
                logger.debug("Downloaded URL to %s", local_path)
            except Exception as e:
                if _tmp_path and os.path.exists(_tmp_path):
                    os.unlink(_tmp_path)
                raise RuntimeError(f"Failed to download {file_path}: {e}") from e

        try:
            # ── 1. 加载文件 ────────────────────────────────────────────────────
            dp = DataPreparation(data_path="")
            new_docs = dp.load_file(local_path)
            if not new_docs:
                logger.warning("No pages loaded from %s.", file_path)
                return None

            # 覆盖展示用的 source
            display_source = source_name or os.path.basename(file_path)
            for doc in new_docs:
                doc.metadata["source"] = display_source

            # ── 2. 切分子 chunks ───────────────────────────────────────────────
            # dp.chunk_documents 内部会自动处理 parent_content 的回溯信息注入
            chunks = dp.chunk_documents(chunk_size=800, chunk_overlap=100)
            if not chunks:
                logger.warning("Empty chunks after splitting. Skipping.")
                return None

            # ── 3. 构建 Milvus 混合索引 ──────────────────────────────────────────
            # index_constructor.build_index 会自动为每个 chunk 注入 course_id
            vector_store = self.index_constructor.build_index(
                chunks, course_id=course_id, drop_old=False
            )
            if not vector_store:
                return None

            # ── 4. 更新检索器 ──────────────────────────────────────────────────
            self.retriever = RetrievalOptimization(vector_store)

            logger.info(
                "Successfully ingested %d chunks from %d pages for course %s.",
                len(chunks),
                len(new_docs),
                course_id,
            )
            return vector_store

        finally:
            if _tmp_path and os.path.exists(_tmp_path):
                os.unlink(_tmp_path)
