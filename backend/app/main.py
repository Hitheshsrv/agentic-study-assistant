"""
FastAPI application entrypoint.

Run locally with:
    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.documents import router as documents_router
from app.api.sessions import router as sessions_router
from app.config import settings

app = FastAPI(
    title="Agentic Study Assistant API",
    description="Phase 1: raw Pydantic + xAI function calling, no orchestration framework.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_ORIGIN_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(documents_router)
app.include_router(sessions_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}
