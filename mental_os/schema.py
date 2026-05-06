"""Runtime validation for public API payloads."""

from typing import Any, Mapping

from mental_os.models import AnalyzeResponse, ValidationResult


ALLOWED_RISK_LEVELS = {"low", "medium", "high", "crisis"}
ALLOWED_MODES = {"analysis", "safety"}
REQUIRED_RESPONSE_KEYS = {
    "mode",
    "risk_level",
    "event",
    "cognitions",
    "emotions",
    "emotion_score",
    "cognitive_biases",
    "deep_needs",
    "pattern_tags",
    "core_insight",
    "actions",
    "support_resources",
    "created_at",
}


def validate_user_input(value: Any) -> ValidationResult:
    if not isinstance(value, str):
        return {"ok": False, "error": "请输入一段文字。"}

    text = value.strip()
    if len(text) < 8:
        return {"ok": False, "error": "请至少写 8 个字，让系统有足够上下文。"}
    if len(text) > 1200:
        return {"ok": False, "error": "内容请控制在 1200 字以内，先聚焦这一刻最重要的困扰。"}

    return {"ok": True, "error": None}


def validate_analysis_response(payload: Mapping[str, Any]) -> AnalyzeResponse:
    missing = REQUIRED_RESPONSE_KEYS - set(payload.keys())
    if missing:
        raise ValueError("analysis response missing keys: " + ", ".join(sorted(missing)))

    if payload["mode"] not in ALLOWED_MODES:
        raise ValueError("invalid response mode")
    if payload["risk_level"] not in ALLOWED_RISK_LEVELS:
        raise ValueError("invalid risk_level")
    if not isinstance(payload["event"], str) or not payload["event"].strip():
        raise ValueError("event must be a non-empty string")
    if not isinstance(payload["core_insight"], str) or not payload["core_insight"].strip():
        raise ValueError("core_insight must be a non-empty string")
    if not isinstance(payload["emotion_score"], int):
        raise ValueError("emotion_score must be an integer")
    if payload["emotion_score"] < 0 or payload["emotion_score"] > 10:
        raise ValueError("emotion_score must be between 0 and 10")

    for key in (
        "cognitions",
        "emotions",
        "cognitive_biases",
        "deep_needs",
        "pattern_tags",
        "actions",
        "support_resources",
    ):
        if not isinstance(payload[key], list):
            raise ValueError(key + " must be a list")
        if any(not isinstance(item, str) or not item.strip() for item in payload[key]):
            raise ValueError(key + " must contain only non-empty strings")

    if payload["mode"] == "analysis" and not payload["actions"]:
        raise ValueError("analysis responses must include actions")
    if payload["mode"] == "safety" and payload["risk_level"] not in {"high", "crisis"}:
        raise ValueError("safety mode requires high or crisis risk")

    return payload  # type: ignore[return-value]
