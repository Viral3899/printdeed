from __future__ import annotations

import json
import os
from typing import Any, Optional

import httpx
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError


class MatchResponse(BaseModel):
    matched_code: Optional[str] = None
    match_confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str


def _get_llm(http_client: httpx.AsyncClient) -> ChatGroq:
    """
    Build a ChatGroq instance backed by the provided httpx.AsyncClient.
    Injecting the client gives us explicit timeout control and a clean
    swap point — swap the client in tests without touching the LLM logic.
    """
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set")
    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=0,
        api_key=api_key,
        async_client=http_client,
    )


async def llm_match_hs_code(
    commodity_desc: str,
    catalog: list[dict[str, Any]],
) -> MatchResponse:
    """
    Match commodity_desc to the best HS code in catalog via Groq.
    Uses httpx.AsyncClient with a 10 s timeout per spec requirement.
    Raises on any failure — caller handles graceful degradation.
    """
    system = SystemMessage(content=(
        "You match a shipment commodity description to the best HS code from a catalog. "
        "Return ONLY valid JSON with keys: matched_code, match_confidence, rationale. "
        "matched_code must be the hs_code string from the catalog or null if no good match. "
        "match_confidence must be a float from 0.0 to 1.0. "
        "Do not include any text outside the JSON object."
    ))
    user = HumanMessage(content=json.dumps({
        "commodity_desc": commodity_desc,
        "catalog": catalog,
        "instruction": "Pick the single best hs_code. If none apply, return null and low confidence.",
    }))

    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as http_client:
        llm = _get_llm(http_client)
        response = await llm.ainvoke([system, user])

    raw = response.content.strip()

    # Strip markdown fences if model wraps output in ```json ... ```
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        parsed = json.loads(raw)
    except Exception as e:
        raise ValueError(f"LLM returned non-JSON: {raw}") from e

    try:
        return MatchResponse.model_validate(parsed)
    except ValidationError as e:
        raise ValueError(f"LLM JSON does not match schema: {e}") from e
