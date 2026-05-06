"""Live multi-agent orchestration for Mental OS."""

from typing import Any, Dict, List, Mapping

from mental_os.llm import ChatJsonClient, MentalOSResponseError
from mental_os.models import RiskLevel, SafetySignal
from mental_os.prompts import ACTION_PROMPT, COGNITIVE_PROMPT, EMOTION_PROMPT, PATTERN_PROMPT, SAFETY_PROMPT
from mental_os.safety import assess_safety


RISK_ORDER = {"low": 0, "medium": 1, "high": 2, "crisis": 3}


class MentalAgentPipeline:
    def __init__(self, client: ChatJsonClient) -> None:
        self._client = client

    def assess_safety(self, text: str) -> SafetySignal:
        local_signal = assess_safety(text)
        if local_signal["risk_level"] in {"high", "crisis"}:
            return local_signal

        try:
            payload = self._client.chat_json(
                "Safety Agent",
                SAFETY_PROMPT,
                {"raw_input": text, "local_signal": local_signal},
            )
            llm_signal = _validate_safety(payload)
        except MentalOSResponseError:
            return local_signal
        return _max_risk_signal(local_signal, llm_signal)

    def analyze(self, text: str, safety_signal: SafetySignal) -> Dict[str, Any]:
        emotion = _validate_emotion(
            self._client.chat_json(
                "Emotion Agent",
                EMOTION_PROMPT,
                {"raw_input": text, "safety_signal": safety_signal},
            )
        )
        cognitive = _validate_cognitive(
            self._client.chat_json(
                "Cognitive Agent",
                COGNITIVE_PROMPT,
                {"raw_input": text, "safety_signal": safety_signal, "emotion": emotion},
            )
        )
        pattern = _validate_pattern(
            self._client.chat_json(
                "Pattern Agent",
                PATTERN_PROMPT,
                {
                    "raw_input": text,
                    "safety_signal": safety_signal,
                    "emotion": emotion,
                    "cognitive": cognitive,
                },
            )
        )
        action = _validate_action(
            self._client.chat_json(
                "Action Agent",
                ACTION_PROMPT,
                {
                    "raw_input": text,
                    "safety_signal": safety_signal,
                    "emotion": emotion,
                    "cognitive": cognitive,
                    "pattern": pattern,
                },
            )
        )

        return {
            "event": cognitive["event"],
            "cognitions": cognitive["cognitions"],
            "emotions": emotion["emotions"],
            "emotion_score": emotion["emotion_score"],
            "cognitive_biases": cognitive["cognitive_biases"],
            "deep_needs": pattern["deep_needs"],
            "pattern_tags": pattern["pattern_tags"],
            "core_insight": pattern["core_insight"],
            "actions": action["actions"],
        }


def _validate_safety(payload: Mapping[str, Any]) -> SafetySignal:
    risk_level = payload.get("risk_level")
    if risk_level not in RISK_ORDER:
        raise MentalOSResponseError("Safety Agent 返回了无效 risk_level。")
    categories = _string_list(payload, "categories", allow_empty=True)
    return {
        "risk_level": risk_level,  # type: ignore[typeddict-item]
        "categories": categories,
        "matched_terms": [],
    }


def _validate_emotion(payload: Mapping[str, Any]) -> Dict[str, Any]:
    score = payload.get("emotion_score")
    if not isinstance(score, int) or score < 0 or score > 10:
        raise MentalOSResponseError("Emotion Agent 返回了无效 emotion_score。")
    return {
        "emotions": _string_list(payload, "emotions"),
        "emotion_score": score,
        "body_signals": _string_list(payload, "body_signals", allow_empty=True),
        "stabilization": _string(payload, "stabilization"),
    }


def _validate_cognitive(payload: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "event": _string(payload, "event"),
        "cognitions": _string_list(payload, "cognitions"),
        "cognitive_biases": _string_list(payload, "cognitive_biases"),
        "balanced_thoughts": _string_list(payload, "balanced_thoughts", allow_empty=True),
    }


def _validate_pattern(payload: Mapping[str, Any]) -> Dict[str, Any]:
    return {
        "deep_needs": _string_list(payload, "deep_needs"),
        "pattern_tags": _string_list(payload, "pattern_tags"),
        "core_insight": _string(payload, "core_insight"),
    }


def _validate_action(payload: Mapping[str, Any]) -> Dict[str, Any]:
    actions = _string_list(payload, "actions")
    if len(actions) > 5:
        actions = actions[:5]
    return {"actions": actions}


def _max_risk_signal(local_signal: SafetySignal, llm_signal: SafetySignal) -> SafetySignal:
    local_level = local_signal["risk_level"]
    llm_level = llm_signal["risk_level"]
    risk_level: RiskLevel = local_level if RISK_ORDER[local_level] >= RISK_ORDER[llm_level] else llm_level
    return {
        "risk_level": risk_level,
        "categories": sorted(set(local_signal["categories"] + llm_signal["categories"])),
        "matched_terms": local_signal["matched_terms"],
    }


def _string(payload: Mapping[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise MentalOSResponseError(key + " 必须是非空字符串。")
    return value.strip()


def _string_list(payload: Mapping[str, Any], key: str, allow_empty: bool = False) -> List[str]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise MentalOSResponseError(key + " 必须是字符串数组。")
    items = [item.strip() for item in value if isinstance(item, str) and item.strip()]
    if not allow_empty and not items:
        raise MentalOSResponseError(key + " 不能为空。")
    return items
