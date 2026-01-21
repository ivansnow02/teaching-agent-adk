"""
FastAPI Microservice for RAG Engine
RAG 引擎微服务

本模块提供独立的 RAG 服务，具备文档增删改查能力。
支持知识库的搜索、上传、列表查询和删除功能。
"""

import logging
import os
import shutil
import tempfile
from typing import List

from dotenv import load_dotenv

# 优先加载环境变量
load_dotenv()

# 显式设置 Hugging Face 环境变量，确保工具库能正确读取
hf_home = os.getenv("HF_HOME")
if hf_home:
    os.environ["HF_HOME"] = os.path.abspath(hf_home)

hf_endpoint = os.getenv("HF_ENDPOINT")
if hf_endpoint:
    os.environ["HF_ENDPOINT"] = hf_endpoint

from fastapi import FastAPI, File, HTTPException, UploadFile, Query, Form
from pydantic import BaseModel, Field
from rag_engine.main import RAGEngine

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 初始化 FastAPI 应用
app = FastAPI(
    title="RAG Engine API",
    description="Teaching Agent 的独立 RAG 服务",
    version="1.0.0",
)

# 初始化 RAGEngine
# 使用全局实例以保持状态 (索引连接, 检索器等)
rag_engine = RAGEngine()
try:
    rag_engine.setup()
    rag_engine.build_knowledge_base()
except Exception as e:
    logger.error(f"RAG 引擎初始化失败: {e}")


# --- 请求/响应模型 ---


class SearchRequest(BaseModel):
    query: str = Field(..., description="搜索查询语句")
    user_id: str = Field(default="system", description="用户 ID (用于数据隔离)")
    limit: int = Field(default=5, description="返回结果数量")


class SearchResult(BaseModel):
    content: str
    metadata: dict
    score: float


class SearchResponse(BaseModel):
    results: List[SearchResult]


class DocumentInfo(BaseModel):
    source: str
    chunks: int
    user_id: str
    total_pages: int = 0


class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]


# --- API 接口 ---


@app.post("/v1/rag/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    """
    搜索知识库中的相关文档。
    """
    if not rag_engine.retriever:
        raise HTTPException(status_code=503, detail="RAG 引擎尚未初始化或索引为空")

    try:
        # 使用 RAGEngine 的检索器进行混合检索
        results = rag_engine.retriever.hybrid_search(
            query=request.query, user_id=request.user_id, top_k=request.limit
        )

        response_results = []
        for doc in results:
            response_results.append(
                SearchResult(
                    content=doc.page_content,
                    metadata=doc.metadata,
                    score=doc.metadata.get("rrf_score", 0.0),
                )
            )

        return SearchResponse(results=response_results)

    except Exception as e:
        logger.exception("搜索过程中发生错误")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/rag/documents")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form(default="system"),
):
    """
    上传并索引新文档。
    """
    if not rag_engine.index_constructor:
        raise HTTPException(status_code=503, detail="RAG 引擎尚未初始化")

    # 创建临时文件保存上传内容
    filename = file.filename or "uploaded_file"
    suffix = os.path.splitext(filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
        shutil.copyfileobj(file.file, tmp_file)
        tmp_path = tmp_file.name

    try:
        # 索引文档 (使用临时文件路径 + 原始文件名作为 source)
        rag_engine.ingest_document(tmp_path, user_id=user_id, source_name=filename)

        return {
            "status": "success",
            "message": f"文档 {filename} 已索引 (User: {user_id}) [无永久存储]",
        }

    except Exception as e:
        logger.exception("文档摄入失败")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.get("/v1/rag/documents", response_model=DocumentListResponse)
async def list_documents(
    user_id: str = Query(default="system", description="要列出文档的用户 ID"),
):
    """
    列出指定用户的所有已索引文档。
    """
    try:
        docs = rag_engine.list_documents(user_id=user_id)

        doc_infos = []
        for d in docs:
            doc_infos.append(
                DocumentInfo(
                    source=d.get("source", "unknown"),
                    chunks=d.get("chunks", 0),
                    user_id=user_id,
                    total_pages=d.get("total_pages", 0),
                )
            )

        return DocumentListResponse(documents=doc_infos)
    except Exception as e:
        logger.exception("列出文档失败")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/v1/rag/documents")
async def delete_document(
    source: str = Query(..., description="要删除的文档 Source 路径或名称"),
    user_id: str = Query(default="system", description="用户 ID"),
):
    """
    从知识库中删除文档及其索引块。
    """
    try:
        success = rag_engine.delete_document(doc_source=source, user_id=user_id)
        if success:
            return {"status": "success", "message": f"文档 {source} 已删除"}
        else:
            raise HTTPException(status_code=404, detail="文档未找到或删除失败")
    except Exception as e:
        logger.exception("删除文档失败")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/rag/reset")
async def reset_knowledge_base():
    """
    完全重置知识库。
    警告：这将删除 Milvus 中的所有数据。
    """
    try:
        success = rag_engine.reset_knowledge_base()
        if success:
            return {
                "status": "success",
                "message": "知识库已重置并重新初始化",
            }
        else:
            raise HTTPException(status_code=500, detail="重置失败")
    except Exception as e:
        logger.exception("重置知识库失败")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """健康检查接口"""
    # 只要 retriever 初始化成功，就认为服务可用 (Readiness Probe)
    status = "ok" if rag_engine.retriever else "initializing"
    return {"status": status}


if __name__ == "__main__":
    import uvicorn

    # 生产环境建议使用 gunicorn 或 multiple workers
    uvicorn.run(app, host="0.0.0.0", port=8001)
