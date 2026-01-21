"""
FastAPI Microservice for RAG Engine

This module provides a standalone RAG service with CRUD capabilities for documents.
It allows searching, uploading, listing, and deleting documents from the knowledge base.
"""

import logging
import os
import shutil
import tempfile
from typing import List

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile, Query, Form
from pydantic import BaseModel, Field

from rag_engine.main import RAGEngine

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="RAG Engine API",
    description="Standalone RAG Service for Teaching Agent",
    version="1.0.0",
)

# Initialize RAGEngine
# We use a global instance to maintain state (loaded index, retriever)
rag_engine = RAGEngine()
try:
    rag_engine.setup()
    rag_engine.build_knowledge_base()
except Exception as e:
    logger.error(f"Failed to initialize RAG Engine: {e}")


# --- Request/Response Models ---


class SearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    user_id: str = Field(default="system", description="User ID for partitioning")
    limit: int = Field(default=5, description="Number of results to return")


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


# --- API Endpoints ---


@app.post("/v1/rag/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    """
    Search the knowledge base for relevant documents.
    """
    if not rag_engine.retriever:
        raise HTTPException(status_code=503, detail="RAG Engine not initialized")

    try:
        # Use hybrid search from RAGEngine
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
        logger.exception("Error during search")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/rag/documents")
async def upload_document(
    file: UploadFile = File(...),
    user_id: str = Form(default="system"),
):
    """
    Upload and index a new document.
    """
    if not rag_engine.index_constructor:
        raise HTTPException(status_code=503, detail="RAG Engine not initialized")

    # Create a temporary file to save the upload
    filename = file.filename or "uploaded_file"
    suffix = os.path.splitext(filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
        shutil.copyfileobj(file.file, tmp_file)
        tmp_path = tmp_file.name

    # Determine permanent storage path
    data_dir = os.getenv("RAG_DATA_PATH", "./data")
    os.makedirs(data_dir, exist_ok=True)
    permanent_path = os.path.join(data_dir, filename)

    try:
        # Copy to permanent storage
        shutil.copy2(tmp_path, permanent_path)

        # Ingest document from permanent path
        rag_engine.ingest_document(
            permanent_path, user_id=user_id, source_name=filename
        )

        return {
            "status": "success",
            "message": f"Document {filename} indexed and saved to {data_dir} for user {user_id}",
        }

    except Exception as e:
        logger.exception("Error during ingestion")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.get("/v1/rag/documents", response_model=DocumentListResponse)
async def list_documents(
    user_id: str = Query(default="system", description="User ID to list documents for"),
):
    """
    List all documents indexed for a specific user.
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
        logger.exception("Error listing documents")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/v1/rag/documents")
async def delete_document(
    source: str = Query(..., description="Source path/name of the document to delete"),
    user_id: str = Query(default="system", description="User ID"),
):
    """
    Delete a document and its chunks from the knowledge base.
    """
    try:
        success = rag_engine.delete_document(doc_source=source, user_id=user_id)
        if success:
            return {"status": "success", "message": f"Document {source} deleted"}
        else:
            raise HTTPException(
                status_code=404, detail="Document not found or delete failed"
            )
    except Exception as e:
        logger.exception("Error deleting document")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v1/rag/reset")
async def reset_knowledge_base():
    """
    Drop the knowledge base and re-initialize from scratch.
    Use this to clear stale data after breaking changes.
    """
    try:
        success = rag_engine.reset_knowledge_base()
        if success:
            return {
                "status": "success",
                "message": "Knowledge base reset and re-initialized",
            }
        else:
            raise HTTPException(status_code=500, detail="Reset failed")
    except Exception as e:
        logger.exception("Error resetting knowledge base")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    status = "ok" if rag_engine.retriever else "initializing"
    return {"status": status}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
