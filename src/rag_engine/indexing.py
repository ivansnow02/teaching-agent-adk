from llama_index.core import VectorStoreIndex, StorageContext
from llama_index.vector_stores.milvus import MilvusVectorStore

from src.rag_engine.settings import URI
from llama_index.core import SimpleDirectoryReader
from src.rag_engine.settings import init_settings
from llama_index.core import Settings


def load_data_from_directory(directory_path: str):
    """
    从指定目录加载数据，返回 LlamaIndex 可用的数据格式。

    Args:
        directory_path: 数据目录路径。

    Returns:
        List[Document]: 加载的文档列表。
    """
    reader = SimpleDirectoryReader(input_dir=directory_path, recursive=True)
    documents = reader.load_data()
    return documents


def get_index():
    init_settings()
    documents = load_data_from_directory("data/")

    # Filter out empty documents to prevent embedding errors
    documents = [doc for doc in documents if doc.text and doc.text.strip()]

    vector_store = MilvusVectorStore(
        uri=URI,
        # token=TOKEN,
        dim=1024,  # vector dimension depends on the embedding model
        # enable_sparse=True,  # enable the default full-text search using BM25
        enable_sparse=True,
        overwrite=True,
    )

    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    index = VectorStoreIndex.from_documents(
        documents, storage_context=storage_context, embed_model=Settings.embed_model
    )
    return index
