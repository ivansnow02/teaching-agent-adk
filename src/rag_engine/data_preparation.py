from collections import Counter
from pathlib import Path
import uuid
import hashlib
from typing import List, Dict, Optional, Any

from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from . import logger


class DataPreparation:
    """负责文档的加载、切分和父子关系映射"""

    def __init__(self, data_path: str):
        self.data_path: str = data_path
        self.documents: List[Document] = []
        self.chunks: List[Document] = []
        # parent_id -> list of child_ids
        self.parent_child_map: Dict[str, List[str]] = {}

    def load_file(
        self, file_path: str, source_identifier: Optional[str] = None
    ) -> List[Document]:
        """加载单个文件到 Document 列表中"""
        new_docs = []
        try:
            logger.info(f"正在加载文件: {file_path}")
            loader = PyPDFLoader(file_path)
            pages = loader.load()

            # 如果未提供 source_identifier，则回退到使用文件路径
            hash_source = source_identifier if source_identifier else file_path

            for i, page in enumerate(pages):
                # 使用基于文件路径(或源标识符)的确定性哈希作为 source_id
                # 确保服务器重启后或使用临时文件时 ID 保持一致
                source_id = hashlib.md5(hash_source.encode()).hexdigest()[:16]
                page_parent_id = f"parent_{source_id}_{i}"

                page.metadata["source"] = file_path
                page.metadata["parent_id"] = page_parent_id
                page.metadata["doc_type"] = "parent_page"
                page.metadata["page"] = i
                # 初始化 length 元数据
                page.metadata["length"] = len(page.page_content)
                new_docs.append(page)
        except Exception as e:
            logger.error(f"加载文件失败 {file_path}: {e}")

        # 将新文档追加到全局列表中
        self.documents.extend(new_docs)
        return new_docs

    def chunk_documents(
        self,
        documents: Optional[List[Document]] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
    ) -> List[Document]:
        """
        将 Document 切分为更小的 chunks。
        如果传入 documents 参数，则只切分这些文档（不影响全局 self.chunks）。
        如果不传，则切分 self.documents 并更新 self.chunks。
        """
        target_docs = documents if documents is not None else self.documents

        if not target_docs:
            logger.warning("没有文档可供切分。")
            return []

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
        )

        raw_chunks = text_splitter.split_documents(target_docs)

        seen_hashes = set()
        deduplicated_chunks = []

        for i, chunk in enumerate(raw_chunks):
            # 计算内容哈希用于去重
            content_hash = hashlib.md5(chunk.page_content.encode("utf-8")).hexdigest()

            if content_hash in seen_hashes:
                logger.debug(f"跳过重复 chunk，哈希值: {content_hash}")
                continue

            seen_hashes.add(content_hash)

            if "chunk_id" not in chunk.metadata:
                chunk_id = str(uuid.uuid4())
                chunk.metadata["chunk_id"] = chunk_id

            chunk.metadata["content_hash"] = content_hash
            chunk.metadata["batch_index"] = i
            chunk.metadata["chunk_size"] = len(chunk.page_content)

            # 更新 parent-child 映射
            parent_id = chunk.metadata.get("parent_id")
            if parent_id:
                if parent_id not in self.parent_child_map:
                    self.parent_child_map[parent_id] = []
                self.parent_child_map[parent_id].append(chunk.metadata["chunk_id"])

            deduplicated_chunks.append(chunk)

        # 只有在处理全部文档时才更新全局 chunks
        if documents is None:
            self.chunks = deduplicated_chunks

        return deduplicated_chunks

    def build_all_parents_docs_map(self) -> Dict[str, Document]:
        """
        构建 parent_id -> Document 的映射。
        用于从子 chunk 的 parent_id 快速查回对应的父文档（例如用于检索命中统计）。
        """
        result: Dict[str, Document] = {}
        for doc in self.documents:
            pid = doc.metadata.get("parent_id")
            if pid:
                result[pid] = doc
        return result

    def get_parent_documents_optimized(
        self, child_chunks: List[Document], all_parents_docs_map: Dict[str, Document]
    ) -> List[Document]:
        """
        根据子 chunk IDs 获取对应的父文档，优化检索结果。
        策略：优先按最大 RRF 分数排序，其次按命中次数排序。
        """
        parent_hit_count: Counter[str] = Counter()
        parent_max_rrf: Dict[str, float] = {}

        for chunk in child_chunks:
            parent_id = chunk.metadata.get("parent_id")
            if parent_id:
                parent_hit_count[parent_id] += 1

                # 记录该父文档对应所有 chunk 中的最大 RRF 分数
                chunk_score = chunk.metadata.get("rrf_score", 0.0)
                current_max = parent_max_rrf.get(parent_id, -1.0)
                if chunk_score > current_max:
                    parent_max_rrf[parent_id] = chunk_score

        # 排序：RRF 分数优先，命中次数次之
        sorted_parent_ids = sorted(
            parent_max_rrf.keys(),
            key=lambda pid: (parent_max_rrf[pid], parent_hit_count[pid]),
            reverse=True,
        )

        final_docs = []
        for pid in sorted_parent_ids:
            parent_doc = all_parents_docs_map.get(pid)
            if parent_doc:
                # 注入检索时的动态元数据
                parent_doc.metadata["retrieval_score"] = parent_hit_count[pid]
                parent_doc.metadata["rrf_score"] = parent_max_rrf[pid]
                final_docs.append(parent_doc)
            else:
                logger.warning(f"在映射中未找到父文档 {pid}。可能是索引已过期。")
        return final_docs
