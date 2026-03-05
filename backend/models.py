"""
OCEAN OF DATA — Pydantic Models
"""
from pydantic import BaseModel
from typing import Optional


class IndicatorOut(BaseModel):
    id: int
    source: str
    category: str
    indicator_code: str
    indicator_name: str
    unit: Optional[str] = None
    description: Optional[str] = None
    source_url: Optional[str] = None
    source_license: Optional[str] = None
    earliest_year: Optional[int] = None
    latest_year: Optional[int] = None


class EntityOut(BaseModel):
    id: int
    iso_code: Optional[str] = None
    name: str
    type: str
    parent_iso: Optional[str] = None
    continent: Optional[str] = None


class DatapointOut(BaseModel):
    year: int
    value: Optional[float] = None
    indicator_name: str
    unit: Optional[str] = None
    source: str
    source_url: Optional[str] = None
    source_license: Optional[str] = None
    entity_name: str
    iso_code: Optional[str] = None
    entity_type: str


class CompareRequest(BaseModel):
    indicator_ids: list[int]
    entity_ids: list[int]
    year_start: int = 1900
    year_end: int = 2024


class SavedQueryIn(BaseModel):
    title: str
    description: Optional[str] = None
    config: dict
    is_public: bool = True


class SavedQueryOut(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    config: dict
    is_public: bool
    created_at: Optional[str] = None
    likes: int = 0


class StatsOut(BaseModel):
    indicators: int
    entities: int
    datapoints: int
    sources: int


class CorrelationRequest(BaseModel):
    indicator_id_x: int
    indicator_id_y: int
    entity_ids: list[int]
    year_start: int = 1900
    year_end: int = 2024


class CorrelationResult(BaseModel):
    r_value: float
    r_squared: float
    interpretation: str
    n_points: int
    indicator_x: str
    indicator_y: str
    data_pairs: list[dict]
