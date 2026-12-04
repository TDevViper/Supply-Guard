from typing import Optional

from pydantic import BaseModel


class NewsEvent(BaseModel):
    id:       int
    title:    str
    country:  str
    risk:     str            # high / medium / low
    category: str            # weather / war / transport / politics
    time:     Optional[str] = "recent"
    source:   Optional[str] = ""
    method:   str = "rules"  # ollama / rules  - how it was classified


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
