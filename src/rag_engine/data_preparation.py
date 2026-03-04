from collections import Counter
from pathlib import Path
import uuid
from langchain_core.documents import Document
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
import hashlib
import os
from . import logger


class DataPreparation:
    def __init__(self, data_path: str):
        self.data_path: str = data_path
        self.documents: list[Document] = []
        self.chunks: list[Document] = []
        self.parent_child_map: dict[
            str, list[str]
        ] = {}  # parent_id -> list of child_ids

    def load_data(self):
        """加载数据目录下的所有 PDF 文件"""
        data_path_obj = Path(self.data_path)
        for file_path in data_path_obj.rglob("*.pdf"):
            self.load_file(str(file_path))

    def load_file(self, file_path: str) -> list[Document]:
        """加载单个文件到 Document 列表中"""
        new_docs = []
        try:
            loader = PyMuPDFLoader(file_path)
            pages = loader.load()

            for i, page in enumerate(pages):
                # Use deterministic parent_id based on source and page number
                # This ensures IDs remain stable across server restarts
                source_id = hashlib.md5(file_path.encode()).hexdigest()[:16]
                page_parent_id = f"parent_{source_id}_{i}"

                page.metadata["source"] = file_path
                page.metadata["parent_id"] = page_parent_id
                page.metadata["doc_type"] = "parent_page"
                page.metadata["page"] = i
                new_docs.append(page)
                self._enhance_metadata(page)
        except Exception as e:
            logger.error(f"Failed to load {file_path}: {e}")

        self.documents.extend(new_docs)
        return new_docs

    def _enhance_metadata(self, document: Document):
        """为 Document 增加额外的元数据"""
        # 这里可以根据需要添加更多的元数据处理逻辑
        document.metadata["length"] = len(document.page_content)
        return document

    def chunk_documents(self, chunk_size=1000, chunk_overlap=200) -> list[Document]:
        """将 Document 切分为更小的 chunks"""
        if not self.documents:
            logger.warning("No documents to chunk. Please load data first.")
            return []

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
        )

        raw_chunks = text_splitter.split_documents(self.documents)

        seen_hashes = set()
        deduplicated_chunks = []

        for i, chunk in enumerate(raw_chunks):
            # Calculate content hash for deduplication
            content_hash = hashlib.md5(chunk.page_content.encode("utf-8")).hexdigest()

            if content_hash in seen_hashes:
                logger.debug(f"Skipping duplicate chunk with hash {content_hash}")
                continue

            seen_hashes.add(content_hash)

            if "chunk_id" not in chunk.metadata:
                chunk_id = str(uuid.uuid4())
                chunk.metadata["chunk_id"] = chunk_id

            chunk.metadata["content_hash"] = content_hash
            chunk.metadata["batch_index"] = i
            chunk.metadata["chunk_size"] = len(chunk.page_content)

            # Update parent-child map
            parent_id = chunk.metadata.get("parent_id")
            if parent_id:
                if parent_id not in self.parent_child_map:
                    self.parent_child_map[parent_id] = []
                self.parent_child_map[parent_id].append(chunk.metadata["chunk_id"])

            deduplicated_chunks.append(chunk)

        self.chunks = deduplicated_chunks
        return deduplicated_chunks

    def build_all_parents_docs_map(self) -> dict[str, Document]:
        """构建 parent_id -> Document 的映射。

        这个映射用于从子 chunk 的 parent_id 快速查回对应的父文档（例如用于检索命中统计）。
        调用时应保证已执行 `load_data()`，这样 `self.documents` 已被填充。
        """
        result: dict[str, Document] = {}
        for doc in self.documents:
            pid = doc.metadata.get("parent_id")
            if pid:
                result[pid] = doc
        return result

    def get_parent_documents_optimized(
        self, child_chunks: list[Document], all_parents_docs_map: dict[str, Document]
    ):
        """根据子 chunk IDs 获取对应的父文档，按照命中次数排序"""
        parent_hit_count: Counter[str] = Counter()
        parent_max_rrf: dict[str, float] = {}

        for chunk in child_chunks:
            parent_id = chunk.metadata.get("parent_id")
            if parent_id:
                parent_hit_count[parent_id] += 1

                # 记录该父文档对应所有 chunk 中的最大 RRF 分数
                chunk_score = chunk.metadata.get("rrf_score", 0.0)
                if (
                    parent_id not in parent_max_rrf
                    or chunk_score > parent_max_rrf[parent_id]
                ):
                    parent_max_rrf[parent_id] = chunk_score

        # Sort predominantly by max RRF score, then by hit count as secondary
        sorted_parent_ids = sorted(
            parent_max_rrf.keys(),
            key=lambda pid: (parent_max_rrf[pid], parent_hit_count[pid]),
            reverse=True,
        )

        final_docs = []
        for pid in sorted_parent_ids:
            parent_doc = all_parents_docs_map.get(pid)
            if parent_doc:
                parent_doc.metadata["retrieval_score"] = parent_hit_count[pid]
                parent_doc.metadata["rrf_score"] = parent_max_rrf[pid]
                final_docs.append(parent_doc)
            else:
                logger.warning(
                    f"Parent doc {pid} not found in map. This may happen if indices are stale."
                )
        return final_docs
