from __future__ import annotations

from ..models import Envelope
from .matching import run_matching_if_needed
from .validation import validate_envelope


async def process_envelope(envelope: Envelope) -> Envelope:
    envelope, _hard_issues, _soft_issues = validate_envelope(envelope)
    # Matching only when commodity_code is below threshold; internal function handles gating.
    # TODO: add destination delivery/routing step here eventually
    envelope = await run_matching_if_needed(envelope)
    return envelope

