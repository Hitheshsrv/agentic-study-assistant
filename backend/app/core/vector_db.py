"""
Qdrant vector database client and embedding model initialization.

Design choices worth understanding:

- We run Qdrant embedded/local via QdrantClient(path=...) rather than
  requiring a separate Qdrant server for Phase 2. This keeps the "just
  clone and run" story intact. Swap to QdrantClient(url=...) for a real
  deployment against a hosted/self-hosted Qdrant instance — nothing else
  in the codebase needs to change since we only ever talk to `get_qdrant_client()`.

- Hybrid search = dense vectors (semantic similarity via BGE embeddings)
  + sparse vectors (lexical/keyword matching via BM25), fused with
  Reciprocal Rank Fusion (RRF). Dense alone misses exact-term matches
  (e.g. a specific formula name); sparse alone misses paraphrases. Hybrid
  covers both, which matters a lot for study notes where students query
  in their own words but source material uses textbook terminology.

- FastEmbed loads models locally (ONNX runtime) — no external embedding
  API calls, no per-request cost or latency to a third party, and it
  works fully offline once models are cached.
"""

import threading
from functools import lru_cache
from typing import Any, Iterable

from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import QdrantClient, models

from app.config import settings

COLLECTION_NAME = "study_notes"

DENSE_MODEL_NAME = "BAAI/bge-small-en-v1.5"
DENSE_VECTOR_SIZE = 384  # bge-small-en-v1.5 output dimension

SPARSE_MODEL_NAME = "Qdrant/bm25"

_DENSE_VECTOR_KEY = "dense"
_SPARSE_VECTOR_KEY = "sparse"

# Embedding models are expensive to load (ONNX session init); load each
# exactly once per process and reuse across requests.
_dense_model_lock = threading.Lock()
_sparse_model_lock = threading.Lock()
_dense_model: TextEmbedding | None = None
_sparse_model: SparseTextEmbedding | None = None


def get_dense_model() -> TextEmbedding:
    global _dense_model
    if _dense_model is None:
        with _dense_model_lock:
            if _dense_model is None:
                _dense_model = TextEmbedding(model_name=DENSE_MODEL_NAME)
    return _dense_model


def get_sparse_model() -> SparseTextEmbedding:
    global _sparse_model
    if _sparse_model is None:
        with _sparse_model_lock:
            if _sparse_model is None:
                _sparse_model = SparseTextEmbedding(model_name=SPARSE_MODEL_NAME)
    return _sparse_model


@lru_cache(maxsize=1)
def get_qdrant_client() -> QdrantClient:
    """
    Return a process-wide Qdrant client, creating the collection with both
    a dense (cosine) vector space and a sparse (BM25) vector space if it
    doesn't already exist.
    """
    client = QdrantClient(path=settings.QDRANT_STORAGE_PATH)

    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config={
                _DENSE_VECTOR_KEY: models.VectorParams(
                    size=DENSE_VECTOR_SIZE,
                    distance=models.Distance.COSINE,
                ),
            },
            sparse_vectors_config={
                _SPARSE_VECTOR_KEY: models.SparseVectorParams(
                    modifier=models.Modifier.IDF,
                ),
            },
        )

    return client


def embed_dense(texts: Iterable[str]) -> list[list[float]]:
    """Embed a batch of texts into dense vectors."""
    model = get_dense_model()
    return [vec.tolist() for vec in model.embed(list(texts))]


def embed_sparse(texts: Iterable[str]) -> list[models.SparseVector]:
    """Embed a batch of texts into BM25 sparse vectors."""
    model = get_sparse_model()
    sparse_embeddings = list(model.embed(list(texts)))
    return [
        models.SparseVector(
            indices=embedding.indices.tolist(),
            values=embedding.values.tolist(),
        )
        for embedding in sparse_embeddings
    ]


def upsert_chunks(points: list[dict[str, Any]]) -> None:
    """
    Insert pre-embedded chunks into the collection.

    Each point dict must have: id (str/int), dense (list[float]),
    sparse (models.SparseVector), and payload (dict).
    """
    client = get_qdrant_client()
    client.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=point["id"],
                vector={
                    _DENSE_VECTOR_KEY: point["dense"],
                    _SPARSE_VECTOR_KEY: point["sparse"],
                },
                payload=point["payload"],
            )
            for point in points
        ],
    )


def hybrid_search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
    """
    Run a hybrid dense+sparse query against the collection, fused with
    Reciprocal Rank Fusion, and return payloads with similarity scores.
    """
    client = get_qdrant_client()

    dense_vec = embed_dense([query])[0]
    sparse_vec = embed_sparse([query])[0]

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        prefetch=[
            models.Prefetch(
                query=dense_vec,
                using=_DENSE_VECTOR_KEY,
                limit=max(top_k * 4, 20),
            ),
            models.Prefetch(
                query=sparse_vec,
                using=_SPARSE_VECTOR_KEY,
                limit=max(top_k * 4, 20),
            ),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        limit=top_k,
        with_payload=True,
    )

    return [
        {
            "score": point.score,
            **(point.payload or {}),
        }
        for point in results.points
    ]


def delete_document_chunks(filename: str) -> int:
    """Delete all chunks belonging to a given source filename. Returns count deleted."""
    client = get_qdrant_client()
    result = client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=models.FilterSelector(
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="filename",
                        match=models.MatchValue(value=filename),
                    )
                ]
            )
        ),
    )
    return 1 if result.status == models.UpdateStatus.COMPLETED else 0


def list_indexed_documents() -> list[dict[str, Any]]:
    """
    Aggregate distinct filenames currently indexed, with chunk counts.
    Scrolls the collection payload-only (no vectors) since Phase 1's
    document set is expected to be small; swap for a proper aggregation
    query if this ever needs to scale past a few thousand chunks.
    """
    client = get_qdrant_client()
    counts: dict[str, int] = {}

    next_offset = None
    while True:
        points, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=256,
            offset=next_offset,
            with_payload=["filename"],
            with_vectors=False,
        )
        for point in points:
            filename = (point.payload or {}).get("filename")
            if filename:
                counts[filename] = counts.get(filename, 0) + 1
        if next_offset is None:
            break

    return [{"filename": name, "chunk_count": count} for name, count in counts.items()]
