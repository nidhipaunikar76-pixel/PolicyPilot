"""Permission-filtered dense and hybrid policy retrieval."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Literal

import chromadb
from pydantic import BaseModel, ConfigDict, Field
from rank_bm25 import BM25Okapi

from src.ingest import CHROMA_DIRECTORY, COLLECTION_NAME
from src.models import AccessLevel, Chunk, UserRole


RetrievalConfig = Literal["config_a", "config_b"]
ROLE_ACCESS: dict[UserRole, tuple[AccessLevel, ...]] = {
    "employee": ("employee",),
    "manager": ("employee", "manager"),
    "hr_ops": ("employee", "manager", "hr_confidential"),
    "admin": ("employee", "manager", "hr_confidential"),
}
RRF_CONSTANT = 60
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


class RetrievedChunk(BaseModel):
    """A policy chunk with its retrieval scores."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    chunk: Chunk
    similarity_score: float = Field(ge=0, le=1)
    rrf_score: float | None = Field(default=None, ge=0)


class RetrievalResult(BaseModel):
    """Ranked authorized chunks and the best dense similarity score."""

    chunks: list[RetrievedChunk]
    top_similarity: float = Field(ge=0, le=1)


def build_metadata_filter(role: UserRole) -> dict[str, object]:
    """Build the mandatory pre-search RBAC and approved-status filter."""
    allowed_access = ROLE_ACCESS[role]
    return {
        "$and": [
            {"status": {"$eq": "approved"}},
            {"access_level": {"$in": list(allowed_access)}},
        ]
    }


def _tokenize(text: str) -> list[str]:
    return TOKEN_PATTERN.findall(text.lower())


def _similarity_from_distance(distance: float, metric: str) -> float:
    if not math.isfinite(distance):
        raise ValueError(f"Chroma returned a non-finite distance: {distance}")
    if metric == "cosine":
        return min(1.0, max(0.0, 1.0 - distance))
    return 1.0 / (1.0 + max(0.0, distance))


def _chunk_from_chroma(chunk_id: str, text: str, metadata: dict) -> Chunk:
    source_metadata = {
        key: metadata[key]
        for key in (
            "doc_id",
            "title",
            "version",
            "status",
            "effective_date",
            "supersedes",
            "owner",
            "access_level",
            "department",
        )
    }
    if source_metadata["supersedes"] == "":
        source_metadata["supersedes"] = None
    return Chunk(
        chunk_id=chunk_id,
        text=text,
        metadata=source_metadata,
        chunk_index=int(metadata["chunk_index"]),
        section_header=metadata.get("section_header"),
    )


def retrieve(
    query: str,
    role: UserRole,
    config: RetrievalConfig = "config_b",
    persist_directory: Path = CHROMA_DIRECTORY,
    collection_name: str = COLLECTION_NAME,
) -> RetrievalResult:
    """Search only role-authorized approved chunks using the selected strategy."""
    if not query.strip():
        raise ValueError("Query must not be empty")
    if config not in ("config_a", "config_b"):
        raise ValueError(f"Unsupported retrieval config: {config}")

    result_limit = 3 if config == "config_a" else 5

    client = chromadb.PersistentClient(path=str(persist_directory))
    collection = client.get_collection(collection_name)
    where = build_metadata_filter(role)

    dense_result = collection.query(
        query_texts=[query],
        n_results=result_limit,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    dense_ids = dense_result["ids"][0]
    dense_documents = dense_result["documents"][0]
    dense_metadatas = dense_result["metadatas"][0]
    dense_distances = dense_result["distances"][0]
    metric = str((collection.metadata or {}).get("hnsw:space", "l2"))

    dense_by_id: dict[str, RetrievedChunk] = {}
    dense_ranks: list[str] = []
    for rank, (chunk_id, text, metadata, distance) in enumerate(
        zip(dense_ids, dense_documents, dense_metadatas, dense_distances),
        start=1,
    ):
        score = _similarity_from_distance(float(distance), metric)
        dense_by_id[chunk_id] = RetrievedChunk(
            chunk=_chunk_from_chroma(chunk_id, text, metadata),
            similarity_score=score,
        )
        dense_ranks.append(chunk_id)

    if not dense_by_id:
        return RetrievalResult(chunks=[], top_similarity=0.0)
    top_similarity = max(item.similarity_score for item in dense_by_id.values())

    if config == "config_a":
        return RetrievalResult(
            chunks=list(dense_by_id.values()),
            top_similarity=top_similarity,
        )

    eligible = collection.get(
        where=where,
        include=["documents", "metadatas"],
    )
    eligible_ids = eligible["ids"]
    if not eligible_ids:
        return RetrievalResult(chunks=[], top_similarity=0.0)

    tokenized_corpus = [_tokenize(text) for text in eligible["documents"]]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = bm25.get_scores(_tokenize(query))
    bm25_ranked = sorted(
        (
            (eligible_ids[index], float(score))
            for index, score in enumerate(bm25_scores)
            if score > 0
        ),
        key=lambda item: (-item[1], item[0]),
    )[:result_limit]
    bm25_ids = [chunk_id for chunk_id, _ in bm25_ranked]

    candidates: dict[str, RetrievedChunk] = dict(dense_by_id)
    for chunk_id in bm25_ids:
        if chunk_id not in candidates:
            index = eligible_ids.index(chunk_id)
            candidates[chunk_id] = RetrievedChunk(
                chunk=_chunk_from_chroma(
                    chunk_id,
                    eligible["documents"][index],
                    eligible["metadatas"][index],
                ),
                similarity_score=0.0,
            )

    fused_scores: dict[str, float] = {}
    for ranked_ids in (dense_ranks, bm25_ids):
        for rank, chunk_id in enumerate(ranked_ids, start=1):
            fused_scores[chunk_id] = fused_scores.get(chunk_id, 0.0) + (
                1.0 / (RRF_CONSTANT + rank)
            )

    ranked_chunks = sorted(
        candidates.values(),
        key=lambda item: (
            -fused_scores[item.chunk.chunk_id],
            -item.similarity_score,
            item.chunk.chunk_id,
        ),
    )[:result_limit]
    return RetrievalResult(
        chunks=[
            item.model_copy(update={"rrf_score": fused_scores[item.chunk.chunk_id]})
            for item in ranked_chunks
        ],
        top_similarity=max(item.similarity_score for item in ranked_chunks),
    )
