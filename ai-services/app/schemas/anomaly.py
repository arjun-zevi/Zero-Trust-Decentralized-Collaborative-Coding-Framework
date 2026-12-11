from pydantic import BaseModel
from pydantic import Field


class AnomalyRequest(BaseModel):
    code: str
    language: str
    normal_samples: list[str] = []


class AnomalyResponse(BaseModel):
    label: str
    anomaly_score: float
    is_suspicious: bool
    features: dict[str, float]
    scores: dict[str, float] = Field(default_factory=dict)
    thresholds: dict[str, float] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list)
