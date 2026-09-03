"""
POST /api/documents/upload  — accept a PDF/Markdown file, chunk it, embed
                               it, and store it in Qdrant.
GET  /api/documents         — list currently indexed documents.
DELETE /api/documents/{filename} — remove a document and its chunks.
"""

import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import settings
from app.core.document_parser import (
    EmptyDocumentError,
    UnsupportedFileTypeError,
    parse_and_chunk_document,
)
from app.core.vector_db import (
    delete_document_chunks,
    embed_dense,
    embed_sparse,
    list_indexed_documents,
    upsert_chunks,
)

router = APIRouter()

_ALLOWED_EXTENSIONS = (".pdf", ".md", ".markdown")


class DocumentSummary(BaseModel):
    filename: str
    chunk_count: int


class UploadResponse(BaseModel):
    filename: str
    chunks_indexed: int


@router.post("/api/documents/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    lower_name = file.filename.lower()
    if not lower_name.endswith(_ALLOWED_EXTENSIONS):
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type. Allowed: {', '.join(_ALLOWED_EXTENSIONS)}",
        )

    file_bytes = await file.read()
    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File is {size_mb:.1f}MB, which exceeds the "
                f"{settings.MAX_UPLOAD_SIZE_MB}MB limit."
            ),
        )

    try:
        chunks = parse_and_chunk_document(file.filename, file_bytes)
    except UnsupportedFileTypeError as e:
        raise HTTPException(status_code=415, detail=str(e))
    except EmptyDocumentError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Failed to parse document: {e}")

    if not chunks:
        raise HTTPException(status_code=422, detail="Document produced no indexable chunks.")

    chunk_texts = [c.chunk_text for c in chunks]

    try:
        dense_vectors = embed_dense(chunk_texts)
        sparse_vectors = embed_sparse(chunk_texts)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Embedding failed: {e}")

    points = [
        {
            "id": str(uuid.uuid4()),
            "dense": dense_vectors[i],
            "sparse": sparse_vectors[i],
            "payload": {
                "filename": file.filename,
                "page_number": chunks[i].page_number,
                "chunk_text": chunks[i].chunk_text,
            },
        }
        for i in range(len(chunks))
    ]

    try:
        upsert_chunks(points)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to index document: {e}")

    return UploadResponse(filename=file.filename, chunks_indexed=len(points))


@router.get("/api/documents", response_model=list[DocumentSummary])
async def get_documents() -> list[DocumentSummary]:
    try:
        docs = list_indexed_documents()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {e}")
    return [DocumentSummary(**doc) for doc in docs]


@router.delete("/api/documents/{filename}")
async def delete_document(filename: str) -> dict:
    try:
        delete_document_chunks(filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {e}")
    return {"filename": filename, "deleted": True}
