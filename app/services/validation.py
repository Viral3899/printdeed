from __future__ import annotations

from datetime import date, datetime, timezone

from ..logging_utils import get_logger
from ..models import AuditEntry, Decision, Envelope, ValidationIssue, ValidationResults

SERVICE_NAME = "validation-service"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def validate_envelope(
    envelope: Envelope,
) -> tuple[Envelope, list[ValidationIssue], list[ValidationIssue]]:
    """
    Run all business validation rules against the envelope.

    Returns the enriched envelope plus two issue lists:
    - hard_issues: structural failures that trigger HTTP 422
    - soft_issues: confidence/date warnings that drive routing but return 200
    """
    threshold = envelope.processing_instructions.confidence_threshold
    hard_issues: list[ValidationIssue] = []
    soft_issues: list[ValidationIssue] = []
    ext = envelope.extraction

    def require_value(field_name: str) -> None:
        f = getattr(ext, field_name, None)
        if f is None or f.value is None or (isinstance(f.value, str) and not f.value.strip()):
            hard_issues.append(ValidationIssue(field=field_name, reason="missing_or_null"))

    require_value("shipment_id")
    require_value("recipient_name")

    code_ok = ext.commodity_code is not None and ext.commodity_code.value not in (None, "")
    desc_ok = ext.commodity_desc is not None and ext.commodity_desc.value not in (None, "")
    if not (code_ok or desc_ok):
        hard_issues.append(
            ValidationIssue(field="commodity_code|commodity_desc", reason="at_least_one_required")
        )

    for field_name in ("shipment_id", "ship_date", "recipient_name", "commodity_code", "commodity_desc"):
        f = getattr(ext, field_name, None)
        if f is None or f.value is None:
            continue
        if f.confidence < threshold:
            soft_issues.append(
                ValidationIssue(
                    field=field_name,
                    reason=f"confidence_below_threshold({f.confidence:.2f} < {threshold:.2f})",
                )
            )

    if ext.ship_date is not None and ext.ship_date.value is not None:
        raw = ext.ship_date.value
        parsed: date | None = None
        try:
            if isinstance(raw, date) and not isinstance(raw, datetime):
                parsed = raw
            elif isinstance(raw, datetime):
                parsed = raw.date()
            elif isinstance(raw, str):
                parsed = date.fromisoformat(raw)
        except Exception:
            parsed = None

        if parsed is None:
            hard_issues.append(ValidationIssue(field="ship_date", reason="invalid_date_format"))
        else:
            today = date.today()
            if parsed > today:
                soft_issues.append(ValidationIssue(field="ship_date", reason="date_in_future"))
            if (today - parsed).days > 365:
                soft_issues.append(ValidationIssue(field="ship_date", reason="date_older_than_365_days"))

    all_issues = [*hard_issues, *soft_issues]
    ok = len(all_issues) == 0

    envelope.validation_results = ValidationResults(
        ok=ok,
        threshold=threshold,
        issues=all_issues,
        checked_at=_utcnow(),
    )

    if ok:
        envelope.decision = Decision(route="auto_approve", reasons=[])
    elif envelope.processing_instructions.hitl_on_failure:
        envelope.decision = Decision(
            route="hitl_review",
            reasons=[f"{i.field}:{i.reason}" for i in all_issues],
        )
    else:
        envelope.decision = Decision(
            route="rejected",
            reasons=[f"{i.field}:{i.reason}" for i in all_issues],
        )

    logger = get_logger(__name__, envelope.envelope_id)
    logger.info(
        "validation_completed",
        extra={
            "hard_issues": [i.model_dump() for i in hard_issues],
            "soft_issues": [i.model_dump() for i in soft_issues],
            "ok": ok,
        },
    )

    envelope.audit.append(
        AuditEntry(
            timestamp=_utcnow(),
            service=SERVICE_NAME,
            action="validate",
            envelope_id=envelope.envelope_id,
            result="ok" if ok else "fail",
            details={
                "threshold": threshold,
                "hard_issues": [i.model_dump() for i in hard_issues],
                "soft_issues": [i.model_dump() for i in soft_issues],
            },
        )
    )

    return envelope, hard_issues, soft_issues
