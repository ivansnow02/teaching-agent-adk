from pathlib import Path
import uuid
from langchain_core.documents import Document
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
import hashlib
from . import logger


class DataPreparation:
    """
    负责文档的加载、元数据增强和分块处理。
    不再维护本地父子映射，回溯逻辑已迁移至 Milvus 元数据存储。
    """

    def __init__(self, data_path: str):
        self.data_path: str = data_path
        self.documents: list[Document] = []
        self.chunks: list[Document] = []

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
                # 基于源文件和页码生成确定性的 parent_id
                source_id = hashlib.md5(file_path.encode()).hexdigest()[:16]
                page_parent_id = f"parent_{source_id}_{i}"

                page.metadata["source"] = Path(file_path).name
                page.metadata["file_path"] = file_path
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
        document.metadata["length"] = len(document.page_content)
        return document

    def chunk_documents(self, chunk_size=1000, chunk_overlap=200) -> list[Document]:
        """将 Document 切分为更小的 chunks，并注入父文档内容以便 Milvus 存储"""
        if not self.documents:
            logger.warning("No documents to chunk. Please load data first.")
            return []

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, chunk_overlap=chunk_overlap, add_start_index=True
        )

        raw_chunks = text_splitter.split_documents(self.documents)

        seen_hashes = set()
        deduplicated_chunks = []

        # 预先构建 parent_id -> content 的映射，避免在循环中重复寻找
        parent_content_map = {
            doc.metadata["parent_id"]: doc.page_content
            for doc in self.documents
            if "parent_id" in doc.metadata
        }

        for i, chunk in enumerate(raw_chunks):
            # 内容哈希去重
            content_hash = hashlib.md5(chunk.page_content.encode("utf-8")).hexdigest()

            if content_hash in seen_hashes:
                logger.debug(f"Skipping duplicate chunk with hash {content_hash}")
                continue

            seen_hashes.add(content_hash)

            if "chunk_id" not in chunk.metadata:
                chunk.metadata["chunk_id"] = str(uuid.uuid4())

            chunk.metadata["content_hash"] = content_hash
            chunk.metadata["batch_index"] = i
            chunk.metadata["chunk_size"] = len(chunk.page_content)

            # 注入父文档内容，以便在 Milvus 中存储
            parent_id = chunk.metadata.get("parent_id")
            if parent_id in parent_content_map:
                chunk.metadata["parent_content"] = parent_content_map[parent_id]

            deduplicated_chunks.append(chunk)

        self.chunks = deduplicated_chunks
        return deduplicated_chunks
