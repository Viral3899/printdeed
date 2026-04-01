from __future__ import annotations

from datetime import datetime, timezone

from ..catalog import CATALOG
from ..logging_utils import get_logger
from ..models import AuditEntry, Decision, Envelope, MatchResults
from .llm_client import llm_match_hs_code

SERVICE_NAME = "matching-service"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _set_hitl(envelope: Envelope, reason: str) -> None:
    if envelope.decision:
        envelope.decision.route = "hitl_review"
        envelope.decision.reasons.append(reason)
    else:
        envelope.decision = Decision(route="hitl_review", reasons=[reason])


async def run_matching_if_needed(envelope: Envelope) -> Envelope:
    threshold = envelope.processing_instructions.confidence_threshold
    ext = envelope.extraction
    logger = get_logger(__name__, envelope.envelope_id)

    if ext.commodity_code is None or ext.commodity_code.value is None:
        return envelope

    # Confidence meets threshold — accept as-is, skip LLM
    if ext.commodity_code.confidence >= threshold:
        envelope.matching_results = MatchResults(
            matched_code=str(ext.commodity_code.value),
            match_confidence=1.0,
            rationale="Confidence met threshold; LLM matching skipped.",
            fallback_used=False,
            source="catalog_exact",
            matched_at=_utcnow(),
        )
        return envelope

    # No description to fall back on
    if ext.commodity_desc is None or ext.commodity_desc.value is None:
        envelope.matching_results = MatchResults(
            matched_code=None,
            match_confidence=0.0,
            rationale="Code below threshold and no description available for fallback.",
            fallback_used=False,
            source="no_match",
            matched_at=_utcnow(),
        )
        _set_hitl(envelope, "matching:no_commodity_desc_for_fallback")
        envelope.audit.append(AuditEntry(
            timestamp=_utcnow(),
            service=SERVICE_NAME,
            action="match",
            envelope_id=envelope.envelope_id,
            result="fail",
            details={"reason": "no_fallback_description", "threshold": threshold},
        ))
        return envelope

    # LangChain + Groq via httpx.AsyncClient
    try:
        result = await llm_match_hs_code(
            commodity_desc=str(ext.commodity_desc.value),
            catalog=[c.model_dump() for c in CATALOG],
        )

        envelope.matching_results = MatchResults(
            matched_code=result.matched_code,
            match_confidence=result.match_confidence,
            rationale=result.rationale,
            fallback_used=True,
            source="llm_match" if result.matched_code else "no_match",
            matched_at=_utcnow(),
        )

        if result.match_confidence < 0.70:
            _set_hitl(envelope, "matching:low_match_confidence(<0.70)")

        envelope.audit.append(AuditEntry(
            timestamp=_utcnow(),
            service=SERVICE_NAME,
            action="match",
            envelope_id=envelope.envelope_id,
            result="ok" if result.matched_code else "fail",
            details={
                "matched_code": result.matched_code,
                "match_confidence": result.match_confidence,
                "threshold": threshold,
                "provider": "groq/langchain",
            },
        ))
        logger.info("matching_completed", extra={
            "matched_code": result.matched_code,
            "confidence": result.match_confidence,
        })

    except Exception as e:
        # Graceful degradation — LLM failures never crash the pipeline
        envelope.matching_results = MatchResults(
            matched_code=None,
            match_confidence=0.0,
            rationale="LLM matching failed; routed to human review.",
            fallback_used=False,
            source="no_match",
            matched_at=_utcnow(),
        )
        _set_hitl(envelope, "matching:llm_failure")
        envelope.audit.append(AuditEntry(
            timestamp=_utcnow(),
            service=SERVICE_NAME,
            action="match",
            envelope_id=envelope.envelope_id,
            result="fail",
            details={"error": type(e).__name__, "message": str(e)},
        ))
        logger.exception("matching_failed", extra={"error": type(e).__name__})

    return envelope
