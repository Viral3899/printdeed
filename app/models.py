from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ExtractedField(BaseModel):
    value: Optional[Any] = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    # TODO: add metadata like source OCR engine, page number, etc.


class Tenant(BaseModel):
    id: str
    name: Optional[str] = None


class Document(BaseModel):
    type: str
    filename: Optional[str] = None
    page_count: Optional[int] = Field(default=None, ge=1)


class Extraction(BaseModel):
    shipment_id: Optional[ExtractedField] = None
    ship_date: Optional[ExtractedField] = None
    recipient_name: Optional[ExtractedField] = None
    commodity_code: Optional[ExtractedField] = None
    commodity_desc: Optional[ExtractedField] = None


class ProcessingInstructions(BaseModel):
    workflow: str
    confidence_threshold: float = Field(..., ge=0.0, le=1.0)
    hitl_on_failure: bool = True


class ValidationIssue(BaseModel):
    field: str
    reason: str


class ValidationResults(BaseModel):
    ok: bool
    threshold: float
    issues: list[ValidationIssue] = Field(default_factory=list)
    checked_at: datetime


class MatchResults(BaseModel):
    matched_code: Optional[str] = None
    match_confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str
    fallback_used: bool
    source: Literal["catalog_exact", "llm_match", "no_match"]
    matched_at: datetime


class Decision(BaseModel):
    route: Literal["auto_approve", "hitl_review", "rejected"]
    reasons: list[str] = Field(default_factory=list)


class AuditEntry(BaseModel):
    timestamp: datetime
    service: str
    action: str
    envelope_id: str
    result: Literal["ok", "fail"]
    details: dict[str, Any] = Field(default_factory=dict)


class Envelope(BaseModel):
    envelope_id: str
    schema_version: str
    tenant: Tenant
    document: Document
    extraction: Extraction
    processing_instructions: ProcessingInstructions

    validation_results: Optional[ValidationResults] = None
    matching_results: Optional[MatchResults] = None
    decision: Optional[Decision] = None
    audit: list[AuditEntry] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    today: date

