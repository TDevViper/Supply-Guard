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
