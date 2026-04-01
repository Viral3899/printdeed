from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest

from app.main import app


# TODO: add more edge cases for date parsing
# TODO: test with actual LLM API once we have budget


def _base_envelope(
    *,
    threshold: float = 0.80,
    hitl_on_failure: bool = True,
    commodity_code_conf: float = 0.95,
    recipient_conf: float = 0.95,
    ship_date: str | None = None,
) -> dict:
    return {
        "envelope_id": "env_20260324_08841",
        "schema_version": "envelope-v1",
        "tenant": {"id": "sample_logistics", "name": "Sample Logistics Inc."},
        "document": {"type": "shipping_manifest", "filename": "manifest.pdf", "page_count": 3},
        "extraction": {
            "shipment_id": {"value": "SHP-2026-08841", "confidence": 0.94},
            "ship_date": {"value": ship_date or (date.today().isoformat()), "confidence": 0.89},
            "recipient_name": {"value": "Johansson & Bäckström AB", "confidence": recipient_conf},
            "commodity_code": {"value": "8471.30.0100", "confidence": commodity_code_conf},
            "commodity_desc": {
                "value": "portable digital automatic data processing machine under 10kg",
                "confidence": 0.96,
            },
        },
        "processing_instructions": {
            "workflow": "manifest-v1",
            "confidence_threshold": threshold,
            "hitl_on_failure": hitl_on_failure,
        },
        "validation_results": None,
        "matching_results": None,
        "decision": None,
        "audit": [],
    }


@pytest.mark.asyncio
async def test_happy_path_auto_approve():
    env = _base_envelope()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/process", json=env)
    assert resp.status_code == 200
    data = resp.json()
    assert data["decision"]["route"] == "auto_approve"
    assert data["validation_results"]["ok"] is True
    assert len(data["audit"]) >= 1


@pytest.mark.asyncio
async def test_low_confidence_recipient_name_hitl_review():
    env = _base_envelope(recipient_conf=0.50, threshold=0.80, hitl_on_failure=True)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/process", json=env)
    assert resp.status_code == 200
    data = resp.json()
    assert data["decision"]["route"] == "hitl_review"
    issues = data["validation_results"]["issues"]
    reasons = [i["reason"] for i in issues if i["field"] == "recipient_name"]
    assert any("confidence_below_threshold" in r for r in reasons)


@pytest.mark.asyncio
async def test_low_confidence_commodity_code_triggers_matching_enrichment(monkeypatch: pytest.MonkeyPatch):
    # Mock the LLM since we don't have a real key in CI
    from app.services.llm_client import MatchResponse

    env = _base_envelope(commodity_code_conf=0.10, threshold=0.80)

    async def _mock_llm_match(*args, **kwargs):
        return MatchResponse(
            matched_code="8471.30.0100",
            match_confidence=0.85,
            rationale="Matched to HS code based on commodity description",
        )

    monkeypatch.setattr("app.services.matching.llm_match_code", _mock_llm_match)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/match", json=env)
    assert resp.status_code == 200
    data = resp.json()
    assert data["matching_results"]["source"] in ("llm_match", "no_match", "catalog_exact")
    assert data["matching_results"]["fallback_used"] is True
    assert data["matching_results"]["matched_at"] is not None


@pytest.mark.asyncio
async def test_invalid_envelope_missing_required_fields_returns_422():
    env = _base_envelope()
    env["extraction"]["shipment_id"]["value"] = None
    env["extraction"]["recipient_name"]["value"] = None
    env["extraction"]["commodity_code"]["value"] = None
    env["extraction"]["commodity_desc"]["value"] = None
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/validate", json=env)
    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["message"] == "Invalid envelope"
    fields = {i["field"] for i in detail["issues"]}
    assert "shipment_id" in fields
    assert "recipient_name" in fields
    assert "commodity_code|commodity_desc" in fields


@pytest.mark.asyncio
async def test_llm_failure_graceful_degradation_routes_hitl_review(monkeypatch: pytest.MonkeyPatch):
    env = _base_envelope(commodity_code_conf=0.10, threshold=0.80)

    async def _boom(*args, **kwargs):
        raise TimeoutError("simulated timeout")

    monkeypatch.setattr("app.services.matching.llm_match_code", _boom)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/match", json=env)

    assert resp.status_code == 200
    data = resp.json()
    assert data["decision"]["route"] == "hitl_review"
    assert data["matching_results"]["source"] == "no_match"
    assert data["matching_results"]["fallback_used"] is False
    assert any(a["action"] == "match" and a["result"] == "fail" for a in data["audit"])


@pytest.mark.asyncio
async def test_ship_date_future_or_too_old_rejected_by_validation():
    env_future = _base_envelope(ship_date=(date.today() + timedelta(days=1)).isoformat())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.post("/validate", json=env_future)
    assert r1.status_code == 200
    assert r1.json()["decision"]["route"] == "hitl_review"

    env_old = _base_envelope(ship_date=(date.today() - timedelta(days=366)).isoformat())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r2 = await client.post("/validate", json=env_old)
    assert r2.status_code == 200
    assert r2.json()["decision"]["route"] == "hitl_review"

