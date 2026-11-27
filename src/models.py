"""Pydantic models shared by corpus ingestion and policy query flows."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


AccessLevel = Literal["employee", "manager", "hr_confidential"]
UserRole = Literal["employee", "manager", "hr_ops", "admin"]
DocumentStatus = Literal["approved", "archived", "draft"]


class DocumentMetadata(BaseModel):
    """Validated YAML frontmatter for one policy document."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    version: str = Field(min_length=1)
    status: DocumentStatus
    effective_date: date
    supersedes: str | None = None
    owner: str = Field(min_length=1)
    access_level: AccessLevel
    department: str = Field(min_length=1)


class Chunk(BaseModel):
    """A text chunk and its source policy metadata."""

    chunk_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    metadata: DocumentMetadata
    chunk_index: int = Field(ge=0)
    section_header: str | None = None


class QueryRequest(BaseModel):
    """A user query with the caller's authenticated role."""

    query: str = Field(min_length=1)
    role: UserRole


class EscalationTicket(BaseModel):
    """A safe, generic handoff payload for policy questions needing review."""

    category: Literal["policy_assistance"]
    status: Literal["open"]
    reason: Literal["policy_assistance_required"]
    query: str
    role: UserRole


class PolicyResponse(BaseModel):
    """A grounded policy answer and its source citations."""

    answer: str
    citations: list[str] = Field(default_factory=list)
    fallback: bool = False
    escalation_ticket: EscalationTicket | None = None
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    latency_ms: float = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0, ge=0)
