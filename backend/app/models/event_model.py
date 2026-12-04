from typing import Literal, Optional

from pydantic import BaseModel


class NewsEvent(BaseModel):
    id:           int
    title:        str
    country:      str
    risk:         str            # high / medium / low
    category:     str            # weather / war / transport / politics
    time:         Optional[str] = "recent"
    source:       Optional[str] = ""
    url:          str = ""
    method:       str = "rules"  # ollama / rules  - how it was classified
    explanation:  str = ""
    cluster_id:   Optional[int] = None
    source_count: int = 1


class RiskCounts(BaseModel):
    high: int = 0
    medium: int = 0
    low: int = 0


class RiskResult(BaseModel):
    country:      str
    risk:         str
    category:     str
    event:        str
    lat:          Optional[float] = None   # None => no map position (e.g. "Global")
    lng:          Optional[float] = None
    total_events: int
    counts:       RiskCounts
    score:        int                      # 0-100 pressure score


class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []


class ChatResponse(BaseModel):
    reply:  str
    method: str   # ollama / rules


class TrendPoint(BaseModel):
    date:   str
    high:   int = 0
    medium: int = 0
    low:    int = 0
    total:  int = 0


class TrendResponse(BaseModel):
    days:          int
    active_days:   int
    series:        list[TrendPoint]
    region_deltas: Optional[RiskCounts] = None


class RegionChange(BaseModel):
    country:   str
    from_risk: str
    to_risk:   str
    direction: str
    event:     str
    category:  str


class ChangeEvent(BaseModel):
    id:         int
    title:      str
    country:    str
    category:   str
    fetched_at: str


class ChangesResponse(BaseModel):
    since:           str
    region_changes:  list[RegionChange]
    new_high_events: list[ChangeEvent]


class FeedbackRequest(BaseModel):
    headline_id:        int
    corrected_risk:     Optional[Literal["high", "medium", "low"]] = None
    corrected_category: Optional[Literal["weather", "war", "transport", "politics"]] = None
    corrected_country:  Optional[str] = None
    note:               str = ""


class FeedbackRecord(BaseModel):
    id:                 int
    headline_id:        int
    title:              str
    predicted_risk:     str
    predicted_category: str
    predicted_country:  str
    corrected_risk:     Optional[str] = None
    corrected_category: Optional[str] = None
    corrected_country:  Optional[str] = None
    note:               str = ""
    created_at:         str


class SupplierCreate(BaseModel):
    name:        str
    country:     str
    city:        str = ""
    category:    str = "general"
    spend_share: float


class SupplierOut(BaseModel):
    id:          int
    name:        str
    country:     str
    city:        str
    category:    str
    spend_share: float
    created_at:  str


class RouteCreate(BaseModel):
    name:        str = ""
    origin:      str
    destination: str
    via_points:  list[str] = []


class RouteOut(BaseModel):
    id:          int
    name:        str
    origin:      str
    destination: str
    via_points:  list[str]
    created_at:  str


class AlternativeRegion(BaseModel):
    country: str
    risk:    str
    score:   int


class SupplierExposure(SupplierOut):
    risk:            str
    lat:             Optional[float] = None
    lng:             Optional[float] = None
    matching_events: int
    top_event:       Optional[str] = None
    alternatives:    list[AlternativeRegion] = []


class RouteExposure(RouteOut):
    risk:            str
    flagged_via:     list[str] = []
    matching_events: int
    top_event:       Optional[str] = None


class ExposureSummary(BaseModel):
    exposure_score:    float
    total_spend_share: float
    high_spend:        float
    medium_spend:      float
    low_spend:         float
    flagged_suppliers: int
    flagged_routes:    int
    suppliers:         list[SupplierExposure]
    routes:            list[RouteExposure]


class CsvImportRequest(BaseModel):
    csv_text: str


class CsvImportResult(BaseModel):
    imported:  int
    skipped:   int
    errors:    list[str]
    suppliers: list[SupplierOut]


class AlertRuleCreate(BaseModel):
    name:             str
    region:           Optional[str] = None
    supplier_id:      Optional[int] = None
    min_risk:         Literal["high", "medium", "low"] = "high"
    category:         Optional[Literal["weather", "war", "transport", "politics"]] = None
    channel:          Literal["in_app", "webhook", "email"] = "in_app"
    cooldown_minutes: int = 60
    digest_mode:      bool = False


class AlertRuleUpdate(BaseModel):
    enabled:          Optional[bool] = None
    cooldown_minutes: Optional[int] = None
    digest_mode:      Optional[bool] = None


class AlertRuleOut(BaseModel):
    id:                int
    name:              str
    region:            Optional[str] = None
    supplier_id:       Optional[int] = None
    supplier_name:     Optional[str] = None
    min_risk:          str
    category:          Optional[str] = None
    channel:           str
    cooldown_minutes:  int
    digest_mode:       bool
    enabled:           bool
    last_triggered_at: Optional[str] = None
    created_at:        str


class AlertHistoryOut(BaseModel):
    id:          int
    rule_id:     int
    rule_name:   str
    headline_id: int
    event_key:   str
    risk:        str
    category:    str
    country:     str
    title:       str
    channel:     str
    status:      str
    attempts:    int
    error:       str
    created_at:  str


class AlertEvalResult(BaseModel):
    since:     str
    evaluated: int
    triggered: int
    suppressed_cooldown: int
    queued_digest: int
