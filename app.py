"""Streamlit demo UI for the PolicyPilot permission-aware RAG assistant."""

from __future__ import annotations

import logging
import time

import streamlit as st

from src.generator import DEFAULT_MODEL, generate_answer
from src.models import QueryRequest, UserRole
from src.retriever import (
    ROLE_ACCESS,
    RetrievalConfig,
    RetrievedChunk,
    build_metadata_filter,
    retrieve,
)


LOGGER = logging.getLogger(__name__)
ROLE_OPTIONS: tuple[UserRole, ...] = ("employee", "manager", "hr_ops", "admin")
CONFIG_OPTIONS: dict[str, RetrievalConfig] = {
    "Config A": "config_a",
    "Config B": "config_b",
}


def _show_sources(chunks: list[RetrievedChunk]) -> None:
    if not chunks:
        return

    st.subheader("Sources")
    for result in chunks:
        chunk = result.chunk
        metadata = chunk.metadata
        label = (
            f"{metadata.title} — {metadata.doc_id}:{metadata.version} "
            f"(effective {metadata.effective_date.isoformat()})"
        )
        with st.expander(label):
            st.markdown(f"**Document ID:** `{metadata.doc_id}`")
            st.markdown(f"**Version:** `{metadata.version}`")
            st.markdown(
                f"**Effective:** {metadata.effective_date.isoformat()}  "
                f"**Status:** {metadata.status}  "
                f"**Access:** {metadata.access_level}"
            )
            st.markdown(
                f"**Owner:** {metadata.owner}  "
                f"**Department:** {metadata.department}"
            )
            if chunk.section_header:
                st.markdown(f"**Section:** {chunk.section_header}")
            st.caption(
                f"Chunk {chunk.chunk_index} · "
                f"Dense similarity {result.similarity_score:.3f}"
                + (
                    f" · RRF score {result.rrf_score:.4f}"
                    if result.rrf_score is not None
                    else ""
                )
            )
            st.markdown(chunk.text)


def main() -> None:
    st.set_page_config(
        page_title="PolicyPilot",
        page_icon="📘",
        layout="wide",
    )
    st.title("PolicyPilot")
    st.caption("Permission-aware answers from the company policy corpus.")
    st.warning(
        "Demo role switcher only: choosing a role is not authentication or "
        "authorization. Do not expose this UI to production users without "
        "server-verified identity and role claims."
    )

    with st.sidebar:
        st.header("Query settings")
        role = st.selectbox("Role", ROLE_OPTIONS, index=0)
        config_label = st.radio(
            "Config",
            tuple(CONFIG_OPTIONS),
            index=1,
            horizontal=True,
        )
        config = CONFIG_OPTIONS[config_label]
        st.caption(
            "Config A: dense vector search, top 3. "
            "Config B: dense + BM25 Reciprocal Rank Fusion, top 5."
        )

    request_query = st.text_area(
        "Ask a policy question",
        placeholder="For example: What is the current domestic meal limit?",
        height=100,
    )
    ask = st.button("Ask PolicyPilot", type="primary")

    if not ask:
        st.info("Choose a role and retrieval configuration, then ask a question.")
        return
    if not request_query.strip():
        st.error("Enter a question before submitting.")
        return

    request = QueryRequest(query=request_query.strip(), role=role)
    metadata_filter = build_metadata_filter(role)
    st.subheader("Answer")
    started = time.perf_counter()
    with st.spinner("Searching authorized policies and preparing an answer..."):
        retrieval_result = retrieve(
            request.query,
            request.role,
            config=config,
        )
        response = generate_answer(request, retrieval_result, model=DEFAULT_MODEL)
    end_to_end_latency_ms = (time.perf_counter() - started) * 1000

    if response.fallback:
        st.info(response.answer)
        st.caption("An escalation ticket payload is available for this request.")
    else:
        st.markdown(response.answer)

    if response.citations:
        st.caption("Verified citations: " + " · ".join(response.citations))

    _show_sources(retrieval_result.chunks)

    st.divider()
    st.subheader("Live telemetry")
    telemetry_columns = st.columns(4)
    telemetry_columns[0].metric("End-to-end latency", f"{end_to_end_latency_ms:.0f} ms")
    telemetry_columns[1].metric(
        "Tokens",
        str(response.total_tokens),
        help=(
            f"Prompt: {response.prompt_tokens}; "
            f"completion: {response.completion_tokens}"
        ),
    )
    telemetry_columns[2].metric("Estimated cost", f"${response.estimated_cost_usd:.6f}")
    telemetry_columns[3].metric(
        "Retrieved chunks",
        str(len(retrieval_result.chunks)),
        help=f"Top similarity: {retrieval_result.top_similarity:.3f}",
    )
    st.markdown("**RBAC filter applied before retrieval**")
    st.json(metadata_filter)
    st.caption(
        "Allowed access levels for the selected demo role: "
        + ", ".join(ROLE_ACCESS[role])
        + ". Only approved documents are searched."
    )
    if response.fallback:
        st.json(response.escalation_ticket.model_dump())

    LOGGER.info(
        "Demo query completed (role=%s, config=%s, chunks=%d, fallback=%s, "
        "latency_ms=%.2f, prompt_tokens=%d, completion_tokens=%d, "
        "estimated_cost_usd=%.8f)",
        role,
        config,
        len(retrieval_result.chunks),
        response.fallback,
        end_to_end_latency_ms,
        response.prompt_tokens,
        response.completion_tokens,
        response.estimated_cost_usd,
    )


if __name__ == "__main__":
    main()
