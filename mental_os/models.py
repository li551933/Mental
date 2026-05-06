"""Typed data contracts for Mental OS analysis responses."""

from typing import List, Literal, Optional, TypedDict


RiskLevel = Literal["low", "medium", "high", "crisis"]
ResponseMode = Literal["analysis", "safety"]


class AnalyzeRequest(TypedDict):
    raw_input: str


class AnalyzeResponse(TypedDict):
    mode: ResponseMode
    risk_level: RiskLevel
    event: str
    cognitions: List[str]
    emotions: List[str]
    emotion_score: int
    cognitive_biases: List[str]
    deep_needs: List[str]
    pattern_tags: List[str]
    core_insight: str
    actions: List[str]
    support_resources: List[str]
    created_at: str


class SafetySignal(TypedDict):
    risk_level: RiskLevel
    categories: List[str]
    matched_terms: List[str]


class ValidationResult(TypedDict):
    ok: bool
    error: Optional[str]
