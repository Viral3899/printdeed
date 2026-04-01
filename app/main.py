from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import FastAPI, HTTPException

# from . import __version__
from . import __version__
from .logging_utils import configure_logging, get_logger
from .models import Envelope, HealthResponse
from .services.matching import run_matching_if_needed
from .services.pipeline import process_envelope
from .services.validation import validate_envelope

SERVICE_NAME = "doc-intel-slice"

configure_logging()
logger = get_logger(__name__)

app = FastAPI(title=SERVICE_NAME, version=__version__)


def _raise_422(envelope_id: str, issues: list[dict[str, Any]]) -> None:
    raise HTTPException(
        status_code=422,
        detail={
            "message": "Invalid envelope",
            "envelope_id": envelope_id,
            "issues": issues,
        },
    )


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", service=SERVICE_NAME, version=__version__, today=date.today())


@app.post("/validate", response_model=Envelope)
async def validate_endpoint(envelope: Envelope) -> Envelope:
    log = get_logger(__name__, envelope.envelope_id)
    enriched, hard_issues, _soft_issues = validate_envelope(envelope)
    if hard_issues:
        log.info("validate_422", extra={"issues": [i.model_dump() for i in hard_issues]})
        _raise_422(envelope.envelope_id, [i.model_dump() for i in hard_issues])
    return enriched


@app.post("/match", response_model=Envelope)
async def match_endpoint(envelope: Envelope) -> Envelope:
    log = get_logger(__name__, envelope.envelope_id)
    enriched, hard_issues, _soft_issues = validate_envelope(envelope)
    if hard_issues:
        log.info("match_422", extra={"issues": [i.model_dump() for i in hard_issues]})
        _raise_422(envelope.envelope_id, [i.model_dump() for i in hard_issues])
    return await run_matching_if_needed(enriched)


@app.post("/process", response_model=Envelope)
async def process_endpoint(envelope: Envelope) -> Envelope:
    enriched, hard_issues, _soft_issues = validate_envelope(envelope)
    if hard_issues:
        _raise_422(envelope.envelope_id, [i.model_dump() for i in hard_issues])
    return await process_envelope(enriched)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
