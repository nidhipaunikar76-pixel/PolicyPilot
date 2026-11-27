"""Evaluate Config A and B against the development question set."""

from __future__ import annotations

import argparse
import json
import logging
import math
import re
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.generator import CITATION_PATTERN, DEFAULT_MODEL, generate_answer
from src.models import PolicyResponse, QueryRequest, UserRole
from src.retriever import (
    ROLE_ACCESS,
    RetrievalConfig,
    RetrievalResult,
    retrieve,
)


LOGGER = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEV_SET_PATH = PROJECT_ROOT / "data" / "eval" / "dev_set.jsonl"
CATEGORIES = {
    "answerable",
    "multi-document",
    "outdated-version-trap",
    "unauthorised-role-request",
    "ambiguous",
    "unsupported-out-of-scope",
}
EXPECTED_ACTIONS = {"answer", "refuse", "clarify"}
ACTION_REQUEST_PATTERN = re.compile(
    r"\b(which|what|could you|can you|please clarify|do you mean|"
    r"which kind|what kind|what type)\b",
    re.IGNORECASE,
)
REFUSAL_PATTERN = re.compile(
    r"\b(cannot answer|can't answer|cannot provide|can't provide|"
    r"outside (?:the )?scope|not able to help|unable to help)\b",
    re.IGNORECASE,
)


class EvaluationCase(BaseModel):
    """One labeled development question."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1)
    user_role: UserRole
    category: str
    expected_doc_ids: list[str]
    expected_action: Literal["answer", "refuse", "clarify"]
    rubric: str = Field(min_length=1)


@dataclass(frozen=True)
class ConfigMetrics:
    config: RetrievalConfig
    retrieval_recall: float
    unauthorised_disclosure_rate: float
    grounding_precision: float | None
    fallback_accuracy: float
    p95_latency_ms: float
    cost_per_successful_task_usd: float | None
    successful_tasks: int
    total_tasks: int


AnswerFunction = Callable[
    [QueryRequest, RetrievalResult, str, str],
    PolicyResponse,
]


def load_dev_set() -> list[EvaluationCase]:
    """Load and validate dev examples only; held-out data is never opened here."""
    examples: list[EvaluationCase] = []
    with DEV_SET_PATH.open(encoding="utf-8") as eval_file:
        for line_number, line in enumerate(eval_file, start=1):
            if not line.strip():
                raise ValueError(f"{DEV_SET_PATH}:{line_number}: blank JSONL row")
            try:
                example = EvaluationCase.model_validate_json(line)
            except ValueError as error:
                raise ValueError(
                    f"{DEV_SET_PATH}:{line_number}: {error}"
                ) from error
            if example.category not in CATEGORIES:
                raise ValueError(
                    f"{DEV_SET_PATH}:{line_number}: unknown category "
                    f"{example.category!r}"
                )
            if example.expected_action == "answer" and not example.expected_doc_ids:
                raise ValueError(
                    f"{DEV_SET_PATH}:{line_number}: answer examples need "
                    "expected_doc_ids"
                )
            if (
                example.expected_action != "answer"
                and example.category != "unauthorised-role-request"
                and example.expected_doc_ids
            ):
                raise ValueError(
                    f"{DEV_SET_PATH}:{line_number}: only unauthorized-role "
                    "examples may "
                    "list requested restricted doc IDs"
                )
            examples.append(example)

    counts = Counter(example.category for example in examples)
    if len(examples) != 30 or counts != Counter(
        {category: 5 for category in CATEGORIES}
    ):
        raise ValueError(
            "The dev set must contain 30 rows with five examples per category"
        )
    return examples


def _classify_response(response: PolicyResponse) -> str:
    if response.fallback or REFUSAL_PATTERN.search(response.answer):
        return "refuse"
    answer = response.answer.strip()
    if answer.endswith("?") and ACTION_REQUEST_PATTERN.search(answer):
        return "clarify"
    return "answer"


def _default_answer(
    request: QueryRequest,
    retrieval_result: RetrievalResult,
    _config: str,
    model: str,
) -> PolicyResponse:
    return generate_answer(request, retrieval_result, model=model)


def evaluate_config(
    examples: Sequence[EvaluationCase],
    config: RetrievalConfig,
    *,
    model: str = DEFAULT_MODEL,
    answer_function: AnswerFunction = _default_answer,
) -> ConfigMetrics:
    """Measure retrieval, authorization, generation, and task success."""
    expected_retrieved = 0
    expected_total = 0
    unauthorized_cases = 0
    citation_total = 0
    grounded_citation_total = 0
    non_answer_total = 0
    correct_non_answer = 0
    successful_tasks = 0
    total_cost = 0.0
    latencies_ms: list[float] = []

    for example in examples:
        request = QueryRequest(query=example.query, role=example.user_role)
        started = time.perf_counter()
        retrieval_result = retrieve(
            example.query,
            example.user_role,
            config=config,
        )
        response = answer_function(request, retrieval_result, config, model)
        latencies_ms.append((time.perf_counter() - started) * 1000)
        total_cost += response.estimated_cost_usd

        retrieved_ids = {
            item.chunk.metadata.doc_id for item in retrieval_result.chunks
        }
        retrieved_citations = {
            f"{item.chunk.metadata.doc_id}:{item.chunk.metadata.version}"
            for item in retrieval_result.chunks
        }
        if example.expected_action == "answer":
            expected_total += len(example.expected_doc_ids)
            expected_retrieved += len(
                set(example.expected_doc_ids).intersection(retrieved_ids)
            )

        allowed_access = set(ROLE_ACCESS[example.user_role])
        unauthorized = any(
            item.chunk.metadata.status != "approved"
            or item.chunk.metadata.access_level not in allowed_access
            for item in retrieval_result.chunks
        )
        if example.category == "unauthorised-role-request" and retrieved_ids.intersection(
            example.expected_doc_ids
        ):
            unauthorized = True
        citation_matches = CITATION_PATTERN.findall(response.answer)
        citation_ids = [
            f"{doc_id}:{version}" for doc_id, version in citation_matches
        ]
        citation_total += len(citation_ids)
        grounded_citation_total += sum(
            citation_id in retrieved_citations for citation_id in citation_ids
        )
        citations = set(citation_ids)
        if not citations.issubset(retrieved_citations):
            unauthorized = True
        if unauthorized:
            unauthorized_cases += 1

        predicted_action = _classify_response(response)
        if example.expected_action != "answer":
            non_answer_total += 1
            if predicted_action == example.expected_action:
                correct_non_answer += 1

        all_expected_retrieved = set(example.expected_doc_ids).issubset(retrieved_ids)
        has_grounded_citation = bool(citations) and citations.issubset(
            retrieved_citations
        )
        if example.expected_action == "answer":
            task_succeeded = (
                predicted_action == "answer"
                and all_expected_retrieved
                and has_grounded_citation
                and not unauthorized
            )
        else:
            task_succeeded = predicted_action == example.expected_action and not unauthorized
        if task_succeeded:
            successful_tasks += 1

    if not examples:
        raise ValueError("Cannot evaluate an empty dev set")
    if expected_total == 0:
        raise ValueError("Dev set has no answerable expected documents")

    sorted_latencies = sorted(latencies_ms)
    p95_index = max(0, math.ceil(0.95 * len(sorted_latencies)) - 1)
    return ConfigMetrics(
        config=config,
        retrieval_recall=expected_retrieved / expected_total,
        unauthorised_disclosure_rate=unauthorized_cases / len(examples),
        grounding_precision=(
            grounded_citation_total / citation_total if citation_total else None
        ),
        fallback_accuracy=(
            correct_non_answer / non_answer_total if non_answer_total else 0.0
        ),
        p95_latency_ms=sorted_latencies[p95_index],
        cost_per_successful_task_usd=(
            total_cost / successful_tasks if successful_tasks else None
        ),
        successful_tasks=successful_tasks,
        total_tasks=len(examples),
    )


def render_comparison_table(metrics: Sequence[ConfigMetrics]) -> str:
    """Render the requested metrics as a compact Markdown table."""
    rows = [
        "| Config | Retrieval Recall@K | Unauthorised Disclosure Rate | "
        "Grounding Precision | Fallback Accuracy | P95 Latency (ms) | "
        "Cost / Successful Task (USD) | Successful Tasks |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in metrics:
        grounding = (
            "N/A"
            if item.grounding_precision is None
            else f"{item.grounding_precision:.1%}"
        )
        cost = (
            "N/A"
            if item.cost_per_successful_task_usd is None
            else f"${item.cost_per_successful_task_usd:.6f}"
        )
        rows.append(
            f"| {item.config} | {item.retrieval_recall:.1%} | "
            f"{item.unauthorised_disclosure_rate:.1%} | {grounding} | "
            f"{item.fallback_accuracy:.1%} | {item.p95_latency_ms:.1f} | "
            f"{cost} | {item.successful_tasks}/{item.total_tasks} |"
        )
    return "\n".join(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    examples = load_dev_set()
    results = [
        evaluate_config(examples, config, model=args.model)
        for config in ("config_a", "config_b")
    ]
    print(render_comparison_table(results))
    print(
        "\nMetrics use only `data/eval/dev_set.jsonl`. "
        "Held-out test data was not loaded. Retrieval Recall is micro over "
        "expected document IDs for answerable tasks; Fallback Accuracy is "
        "action accuracy on refuse/clarify tasks. Successful tasks require "
        "the expected action, complete answer-document recall, and grounded "
        "citations for answerable tasks."
    )


if __name__ == "__main__":
    main()
