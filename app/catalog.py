from __future__ import annotations

from pydantic import BaseModel, Field


class CommodityRecord(BaseModel):
    hs_code: str = Field(..., examples=["8471.30.0100"])
    description: str
    category: str
    restricted: bool
    typical_weight_kg: float


CATALOG: list[CommodityRecord] = [
    CommodityRecord(
        hs_code="8471.30.0100",
        description="Portable digital automatic data processing machine (laptop), <=10 kg",
        category="electronics",
        restricted=False,
        typical_weight_kg=2.2,
    ),
    CommodityRecord(
        hs_code="8517.12.0000",
        description="Smartphone for cellular networks (handset)",
        category="electronics",
        restricted=False,
        typical_weight_kg=0.2,
    ),
    CommodityRecord(
        hs_code="8504.40.9550",
        description="AC/DC power adapter (switching power supply), <=1 kW",
        category="electronics",
        restricted=False,
        typical_weight_kg=0.4,
    ),
    CommodityRecord(
        hs_code="6203.42.4010",
        description="Men's cotton denim trousers (jeans)",
        category="apparel",
        restricted=False,
        typical_weight_kg=0.7,
    ),
    CommodityRecord(
        hs_code="9403.60.8081",
        description="Wooden household furniture (flat-pack shelves/cabinets)",
        category="furniture",
        restricted=False,
        typical_weight_kg=18.0,
    ),
    CommodityRecord(
        hs_code="3004.90.9295",
        description="Medicaments in measured doses (non-antibiotic), retail packaging",
        category="pharma",
        restricted=True,
        typical_weight_kg=0.1,
    ),
    CommodityRecord(
        hs_code="1806.32.9000",
        description="Chocolate bars, filled or unfilled",
        category="food",
        restricted=False,
        typical_weight_kg=1.0,
    ),
    CommodityRecord(
        hs_code="2710.19.1000",
        description="Petroleum oils and preparations, lubricating oils",
        category="chemicals",
        restricted=True,
        typical_weight_kg=20.0,
    ),
    CommodityRecord(
        hs_code="9018.90.7500",
        description="Medical diagnostic instruments (e.g., digital thermometer kits)",
        category="medical_devices",
        restricted=True,
        typical_weight_kg=0.6,
    ),
    CommodityRecord(
        hs_code="3926.90.9990",
        description="Other articles of plastics (assorted plastic fittings/accessories)",
        category="plastics",
        restricted=False,
        typical_weight_kg=3.0,
    ),
]
