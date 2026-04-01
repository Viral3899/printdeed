# doc-intel-slice

A FastAPI microservice that validates, matches, and routes shipment envelopes
through a document intelligence pipeline. Basically: extract → validate → match → decide.

---

## Project layout

```
pntdeed/
├── Designnotes.md          # Design notes and documentation
├── README.md               # This file
├── pyproject.toml          # Project configuration
├── requirements.txt        # Python dependencies
├── run.py                  # Convenience script to run the app
├── app/
│   ├── __init__.py          # package + __version__
│   ├── main.py              # FastAPI app + endpoints
│   ├── models.py            # Pydantic models
│   ├── catalog.py           # In-memory HS-code commodity catalog
│   ├── logging_utils.py     # Structured logging with envelope_id
│   └── services/
│       ├── __init__.py
│       ├── validation.py    # Business validation rules
│       ├── matching.py      # Jaccard keyword matching against catalog
│       ├── pipeline.py      # validate → match pipeline
│       └── llm_client.py    # LLM client for matching
├── tests/
│   ├── __init__.py
│   └── test_endpoints.py
└── __pycache__/            # Python cache (ignored)
```

---

## Setup (3 commands)

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://localhost:8000/docs

Or use the convenience script:
```bash
python run.py
```

---

## Endpoints

| Method | Path        | Description                                  |
|--------|-------------|----------------------------------------------|
| GET    | `/health`   | Liveness check                               |
| POST   | `/validate` | Validate envelope, return enriched envelope  |
| POST   | `/match`    | Validate + catalog match                     |
| POST   | `/process`  | Full pipeline — validate → match → decision  |

---

## Matching

When `commodity_code.confidence` is below the threshold, we fall back to matching `commodity_desc` 
against the in-memory catalog using an LLM call. Works pretty well in practice.

- Match confidence ≥ 0.70 → `llm_match`, code accepted
- Match confidence < 0.70 → match accepted but routed to `hitl_review` 
- No match found → `no_match`, routed to `hitl_review`
- LLM fails/times out → graceful degradation, no crash

---

## Run tests

```bash
python -m pytest -v
```

---

## Example request

```bash
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{
    "envelope_id": "ENV-001",
    "schema_version": "1.0",
    "tenant": {"id": "t1", "name": "Acme"},
    "document": {"type": "shipping_label", "filename": "label.pdf", "page_count": 1},
    "extraction": {
      "shipment_id":    {"value": "SHP-123",    "confidence": 0.95},
      "recipient_name": {"value": "Jane Doe",   "confidence": 0.92},
      "commodity_code": {"value": "8471.30.0100", "confidence": 0.88},
      "commodity_desc": {"value": "portable digital automatic data processing machine", "confidence": 0.90},
      "ship_date":      {"value": "2025-01-15", "confidence": 0.85}
    },
    "processing_instructions": {
      "workflow": "standard",
      "confidence_threshold": 0.80,
      "hitl_on_failure": true
    }
  }'
```

## What's not done yet

- Restricted commodity flagging (catalog has the flag but we're not checking it)
- Rate limiting on endpoints
- Structured output from LLM (currently parsing markdown which is fragile)
- Request correlation tracking beyond envelope_id  
- Persistent audit trail (it's in-memory for now)
