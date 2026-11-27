"""Grounded OpenAI answer generation with safe fallback and citation checks."""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Sequence
from typing import Any

from openai import OpenAI

from src.models import EscalationTicket, PolicyResponse, QueryRequest
from src.retriever import RetrievalConfig, RetrievalResult, RetrievedChunk, retrieve


LOGGER = logging.getLogger(__name__)
FALLBACK_MESSAGE = (
    "I can't provide an answer based on the available policy information. "
    "Please contact People Operations for assistance."
)
PROVIDER_UNAVAILABLE_MESSAGE = (
    "The policy assistant is temporarily unavailable. "
    "Please contact People Operations for assistance."
)
DEFAULT_SIMILARITY_THRESHOLD = 0.35
OPENAI_DEFAULT_MODEL = "gpt-4o-mini"
OLLAMA_DEFAULT_MODEL = "qwen2.5:3b"
OLLAMA_BASE_URL = "http://localhost:11434/v1"
CITATION_PATTERN = re.compile(
    r"\[([A-Za-z0-9][A-Za-z0-9._-]*):([A-Za-z0-9][A-Za-z0-9._-]*)\]"
)
BRACKET_CONTENT_PATTERN = re.compile(r"\[([^\[\]\r\n]+)\]")
POLICY_ID_PATTERN = re.compile(r"POL-[A-Za-z0-9][A-Za-z0-9._-]*")
MODEL_PRICING_USD_PER_MILLION: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
}


def _has_openai_api_key() -> bool:
    return bool(os.getenv("OPENAI_API_KEY", "").strip())


def _default_model() -> str:
    if _has_openai_api_key():
        return os.getenv("OPENAI_MODEL", OPENAI_DEFAULT_MODEL).strip() or (
            OPENAI_DEFAULT_MODEL
        )
    return os.getenv("OLLAMA_MODEL", OLLAMA_DEFAULT_MODEL).strip() or (
        OLLAMA_DEFAULT_MODEL
    )


DEFAULT_MODEL = _default_model()


def _fallback(
    request: QueryRequest,
    *,
    message: str = FALLBACK_MESSAGE,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    latency_ms: float = 0,
    estimated_cost_usd: float = 0,
) -> PolicyResponse:
    return PolicyResponse(
        answer=message,
        fallback=True,
        escalation_ticket=EscalationTicket(
            category="policy_assistance",
            status="open",
            reason="policy_assistance_required",
            query=request.query,
            role=request.role,
        ),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        latency_ms=latency_ms,
        estimated_cost_usd=estimated_cost_usd,
    )


def _build_context(chunks: Sequence[RetrievedChunk]) -> tuple[str, set[str]]:
    entries: list[str] = []
    allowed_citations: set[str] = set()
    for item in chunks:
        metadata = item.chunk.metadata
        citation_id = f"{metadata.doc_id}:{metadata.version}"
        allowed_citations.add(citation_id)
        metadata_prefix = (
            f"[{metadata.doc_id} | {metadata.title} | {metadata.version} | "
            f"{metadata.effective_date.isoformat()}]\n"
        )
        policy_text = item.chunk.text.removeprefix(metadata_prefix)
        entries.append(
            f"Source [{citation_id}]\n"
            f"Title: {metadata.title}\n"
            f"Effective date: {metadata.effective_date.isoformat()}\n"
            f"Policy text:\n{policy_text}"
        )
    return "\n\n---\n\n".join(entries), allowed_citations


def _normalize_bare_citations(
    answer: str,
    chunks: Sequence[RetrievedChunk],
) -> tuple[str, bool]:
    """Normalize malformed citations only when one retrieved source is unambiguous."""
    versions_by_doc_id: dict[str, set[str]] = {}
    for item in chunks:
        metadata = item.chunk.metadata
        versions_by_doc_id.setdefault(metadata.doc_id, set()).add(metadata.version)

    valid_source_ids = {
        f"{doc_id}:{version}"
        for doc_id, versions in versions_by_doc_id.items()
        for version in versions
    }
    citations_are_safe = True

    def normalize_citation(match: re.Match[str]) -> str:
        nonlocal citations_are_safe
        content = match.group(1).strip()
        if content in valid_source_ids:
            return f"[{content}]"

        for doc_id, versions in versions_by_doc_id.items():
            if content != doc_id:
                continue
            if len(versions) == 1:
                return f"[{doc_id}:{next(iter(versions))}]"
            citations_are_safe = False
            return match.group(0)

        matching_sources = [
            source_id
            for source_id in valid_source_ids
            if content.startswith(source_id)
            and content[len(source_id):].startswith((":", " "))
        ]
        if len(matching_sources) == 1:
            return f"[{matching_sources[0]}]"
        if len(matching_sources) > 1 or POLICY_ID_PATTERN.match(content):
            citations_are_safe = False
        return match.group(0)

    normalized = BRACKET_CONTENT_PATTERN.sub(normalize_citation, answer)
    return normalized, citations_are_safe


def _estimated_cost(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    *,
    provider: str,
) -> float:
    if provider == "ollama":
        return 0.0
    try:
        input_rate, output_rate = MODEL_PRICING_USD_PER_MILLION[model]
    except KeyError as error:
        raise ValueError(
            f"No pricing configured for model {model!r}; add its input/output rates"
        ) from error
    return (
        prompt_tokens * input_rate + completion_tokens * output_rate
    ) / 1_000_000


def generate_answer(
    request: QueryRequest,
    retrieval: RetrievalResult,
    *,
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    model: str | None = None,
    client: Any | None = None,
) -> PolicyResponse:
    """Generate a cited answer only when authorized, relevant context exists."""
    if not 0 <= similarity_threshold <= 1:
        raise ValueError("similarity_threshold must be between 0 and 1")
    if not retrieval.chunks or retrieval.top_similarity < similarity_threshold:
        return _fallback(request)

    context, allowed_citations = _build_context(retrieval.chunks)
    if not allowed_citations:
        return _fallback(request)
    uses_openai = _has_openai_api_key()
    provider = "openai" if uses_openai else "ollama"
    selected_model = model if model is not None else _default_model()
    citation_example = min(allowed_citations)
    if provider == "openai" and selected_model not in MODEL_PRICING_USD_PER_MILLION:
        raise ValueError(
            f"No pricing configured for model {selected_model!r}; "
            "add its input/output rates"
        )

    system_prompt = (
        "You are PolicyPilot, a permission-aware company policy assistant. "
        "Answer only from the authorized policy context in the user message. "
        "Every factual claim must end with an exact [doc_id:version] citation "
        "copied from a Source label in that context. One-shot example: if a "
        f"Source label is [{citation_example}], write exactly "
        f"'The policy says ... [{citation_example}]'. Do not put an effective "
        "date, title, section heading, or any other text inside the citation "
        "brackets; do not omit the version or invent a source ID. The context "
        "has already been filtered for the caller's "
        "permissions; do not refuse solely because the question mentions a role "
        "or access level. If the context does not answer, say that you cannot "
        "determine the answer from these policies. Do not reveal access controls "
        "or speculate about missing or restricted policies."
    )
    prompt = (
        f"Authorized policy context:\n{context}\n\n"
        f"User question:\n{request.query}"
    )

    started = time.perf_counter()
    try:
        if client is not None:
            llm_client = client
        elif provider == "ollama":
            llm_client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
        else:
            llm_client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        completion = llm_client.chat.completions.create(
            model=selected_model,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {"role": "user", "content": prompt},
            ],
        )
    except Exception:
        latency_ms = (time.perf_counter() - started) * 1000
        LOGGER.exception(
            "Policy generation failed (provider=%s, model=%s)",
            provider,
            selected_model,
        )
        return _fallback(
            request,
            message=PROVIDER_UNAVAILABLE_MESSAGE,
            latency_ms=latency_ms,
        )

    latency_ms = (time.perf_counter() - started) * 1000
    usage = completion.usage
    prompt_tokens = int(usage.prompt_tokens) if usage is not None else 0
    completion_tokens = int(usage.completion_tokens) if usage is not None else 0
    total_tokens = int(usage.total_tokens) if usage is not None else (
        prompt_tokens + completion_tokens
    )
    cost = _estimated_cost(
        selected_model,
        prompt_tokens,
        completion_tokens,
        provider=provider,
    )
    LOGGER.info(
        "Completed policy generation (provider=%s, model=%s, prompt_tokens=%d, "
        "completion_tokens=%d, latency_ms=%.2f, estimated_cost_usd=%.8f)",
        provider,
        selected_model,
        prompt_tokens,
        completion_tokens,
        latency_ms,
        cost,
    )

    raw_answer = completion.choices[0].message.content
    if not isinstance(raw_answer, str) or not raw_answer.strip():
        raise RuntimeError("The language model returned an empty answer")

    answer, citations_unambiguous = _normalize_bare_citations(
        raw_answer.strip(),
        retrieval.chunks,
    )
    citations = CITATION_PATTERN.findall(answer)
    cited_ids = {f"{doc_id}:{version}" for doc_id, version in citations}
    if not citations:
        citation_issue = "missing_citation"
    elif not citations_unambiguous:
        citation_issue = "ambiguous_bare_doc_id"
    elif not cited_ids.issubset(allowed_citations):
        citation_issue = "citation_not_in_retrieved_context"
    else:
        citation_issue = None

    if citation_issue is not None:
        if LOGGER.isEnabledFor(logging.DEBUG):
            LOGGER.debug(
                "Rejected raw model output (citation_issue=%s, provider=%s, "
                "model=%s): %r",
                citation_issue,
                provider,
                selected_model,
                raw_answer,
            )
        LOGGER.warning(
            "Discarded generated answer due to citation validation "
            "(reason=%s, provider=%s, model=%s, retrieved_chunks=%d)",
            citation_issue,
            provider,
            selected_model,
            len(retrieval.chunks),
        )
        return _fallback(
            request,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            latency_ms=latency_ms,
            estimated_cost_usd=cost,
        )

    return PolicyResponse(
        answer=answer.strip(),
        citations=sorted(cited_ids),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        latency_ms=latency_ms,
        estimated_cost_usd=cost,
    )


def generate_for_query(
    request: QueryRequest,
    *,
    config: RetrievalConfig = "config_b",
    similarity_threshold: float | None = None,
    model: str | None = None,
    client: Any | None = None,
) -> PolicyResponse:
    """Retrieve with pre-search RBAC, then generate or return the safe fallback."""
    retrieval = retrieve(request.query, request.role, config=config)
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else float(os.getenv("POLICY_SIMILARITY_THRESHOLD", DEFAULT_SIMILARITY_THRESHOLD))
    )
    return generate_answer(
        request,
        retrieval,
        similarity_threshold=threshold,
        model=model,
        client=client,
    )
