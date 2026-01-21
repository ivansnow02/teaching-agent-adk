import os
from typing import List, Optional, Dict, Any
from langchain_core.documents import Document
from pymilvus import (
    connections,
    utility,
    Collection,
    CollectionSchema,
    FieldSchema,
    DataType,
)
from milvus_model.hybrid import BGEM3EmbeddingFunction
from . import logger


class IndexConstructor:
    """初始化和构建 Milvus 混合检索索引"""

    def __init__(self):
        self.collection_name = "teaching_agent_docs"
        self.ef = None
        self.setup_embedding()

    def setup_embedding(self):
        """初始化 BGE-M3 模型，用于生成 Dense 和 Sparse 向量"""
        logger.info("Initializing BGE-M3 model (this may download model files)...")

        # 从环境变量解析缓存目录
        hf_home = os.getenv("HF_HOME", "data/models/huggingface")
        cache_dir = os.path.abspath(hf_home)
        os.makedirs(cache_dir, exist_ok=True)

        logger.info(f"Using Hugging Face cache directory: {cache_dir}")

        # 初始化模型 (支持 FP32 以避免 CPU 兼容性问题, 若有 GPU 可开启 use_fp16=True)
        self.ef = BGEM3EmbeddingFunction(
            use_fp16=False, device="cpu", cache_dir=cache_dir
        )
        logger.info("BGE-M3 model initialized.")

    def build_index(
        self,
        chunks: List[Document],
        user_id: str = "system",
        drop_old: bool = False,
    ) -> Collection:
        """构建包含 Dense 和 Sparse 向量的 Milvus 集合"""
        if not chunks:
            raise ValueError("Chunks list is empty.")

        self._connect_milvus()

        # 如果需要重建索引，先删除旧集合
        if drop_old and utility.has_collection(self.collection_name):
            utility.drop_collection(self.collection_name)
            logger.info(f"Dropped existing collection: {self.collection_name}")

        collection = self._get_or_create_collection()

        # 准备插入数据
        texts = [c.page_content for c in chunks]

        # 1. 生成嵌入 (Dense + Sparse)
        logger.info(f"Encoding {len(texts)} documents with BGE-M3...")
        embeddings = self.ef.encode_documents(texts)
        # embeddings 是一个字典: {'dense': [...], 'sparse': [...]}

        dense_vectors = embeddings["dense"]
        sparse_vectors = embeddings["sparse"]

        # 2. 构造 Entity 列表
        entities = []
        for i, chunk in enumerate(chunks):
            # 复制并规范化 metadata
            meta = chunk.metadata.copy()
            meta["user_id"] = user_id

            # 将稀疏向量 (scipy csr/coo) 转换为 Milvus 需要的字典格式 {index: value}
            row = sparse_vectors[i]
            if hasattr(row, "tocsr"):
                row = row.tocsr()

            # 安全提取 indices 和 data
            sparse_dict = {int(k): float(v) for k, v in zip(row.indices, row.data)}

            entity = {
                "user_id": user_id,
                "content": chunk.page_content,
                "metadata": meta,
                "dense_vector": dense_vectors[i],
                "sparse_vector": sparse_dict,
            }
            entities.append(entity)

        # 3. 插入 Milvus
        logger.info("Inserting entities into Milvus...")
        collection.insert(entities)
        logger.info(f"Inserted {len(entities)} entities.")

        # 4. 创建索引 (如果尚不存在)
        if not collection.has_index():
            logger.info("Creating indices...")
            # Dense 向量索引 (IVF_FLAT)
            index_params_dense = {
                "metric_type": "COSINE",
                "index_type": "IVF_FLAT",
                "params": {"nlist": 128},
            }
            collection.create_index("dense_vector", index_params_dense)

            # Sparse 向量索引 (SPARSE_INVERTED_INDEX)
            index_params_sparse = {
                "metric_type": "IP",  # 稀疏向量一般使用内积
                "index_type": "SPARSE_INVERTED_INDEX",
                "params": {"drop_ratio_build": 0.2},
            }
            collection.create_index("sparse_vector", index_params_sparse)
            logger.info("Indices created.")

        # 加载集合到内存以供检索
        collection.load()
        return collection

    def _connect_milvus(self):
        """连接到 Milvus 服务"""
        milvus_host = os.getenv("MILVUS_HOST", "localhost")
        milvus_port = os.getenv("MILVUS_PORT", "19530")
        try:
            connections.connect(
                alias="default", host=milvus_host, port=int(milvus_port)
            )
        except Exception as e:
            logger.error(f"Milvus connection failed: {e}")
            raise

    def _get_or_create_collection(self) -> Collection:
        """获取或创建 Milvus 集合"""
        if utility.has_collection(self.collection_name):
            return Collection(self.collection_name)

        # 定义 Schema
        fields = [
            # 主键 (Auto ID)
            FieldSchema(name="pk", dtype=DataType.INT64, is_primary=True, auto_id=True),
            # 分区键 user_id
            FieldSchema(
                name="user_id",
                dtype=DataType.VARCHAR,
                max_length=64,
                is_partition_key=True,
            ),
            # 内容文本
            FieldSchema(name="content", dtype=DataType.VARCHAR, max_length=65535),
            # 元数据 (JSON)
            FieldSchema(name="metadata", dtype=DataType.JSON),
            # Dense Vector (BGE-M3 维度 1024)
            FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=1024),
            # Sparse Vector
            FieldSchema(name="sparse_vector", dtype=DataType.SPARSE_FLOAT_VECTOR),
        ]
        schema = CollectionSchema(
            fields, "Teaching Agent Knowledge Base with Hybrid Search"
        )
        return Collection(self.collection_name, schema)

    def load_index(self) -> Optional[Collection]:
        """尝试加载已存在的索引集合，若不存在返回 None"""
        try:
            self._connect_milvus()
            if utility.has_collection(self.collection_name):
                col = Collection(self.collection_name)
                col.load()
                return col
            return None
        except Exception as e:
            logger.error(f"Failed to load index: {e}")
            return None
