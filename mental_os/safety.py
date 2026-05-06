"""Rule-based safety triage for the mock Mental OS backend."""

from typing import Dict, Iterable, List, Tuple

from mental_os.models import RiskLevel, SafetySignal


CRISIS_TERMS = {
    "self_harm": ("自杀", "不想活", "活不下去", "结束生命", "割腕", "跳楼", "自残", "suicide", "kill myself"),
    "harm_others": ("杀了他", "杀了她", "杀人", "砍人", "报复他们", "kill him", "kill her"),
}

HIGH_RISK_TERMS = {
    "abuse": ("家暴", "虐待", "被打", "被控制", "性侵", "强迫发生关系"),
    "severe_symptoms": ("幻听", "幻觉", "被监视", "有人跟踪我", "控制我的思想"),
    "minor_risk": ("未成年", "我是初中生", "我是高中生", "不敢告诉父母"),
}


def assess_safety(text: str) -> SafetySignal:
    normalized = text.lower()
    crisis_matches = _match_terms(normalized, CRISIS_TERMS)
    if crisis_matches:
        return {
            "risk_level": "crisis",
            "categories": sorted(crisis_matches.keys()),
            "matched_terms": _flatten_matches(crisis_matches.values()),
        }

    high_matches = _match_terms(normalized, HIGH_RISK_TERMS)
    if high_matches:
        return {
            "risk_level": "high",
            "categories": sorted(high_matches.keys()),
            "matched_terms": _flatten_matches(high_matches.values()),
        }

    medium_terms = ("崩溃", "撑不住", "失控", "panic", "绝望", "麻木")
    matched_medium = [term for term in medium_terms if term in normalized]
    if matched_medium:
        return {
            "risk_level": "medium",
            "categories": ["acute_distress"],
            "matched_terms": matched_medium,
        }

    return {"risk_level": "low", "categories": [], "matched_terms": []}


def is_high_risk(risk_level: RiskLevel) -> bool:
    return risk_level in {"high", "crisis"}


def _match_terms(text: str, groups: Dict[str, Iterable[str]]) -> Dict[str, List[str]]:
    matches: Dict[str, List[str]] = {}
    for category, terms in groups.items():
        found = [term for term in terms if term.lower() in text]
        if found:
            matches[category] = found
    return matches


def _flatten_matches(groups: Iterable[Iterable[str]]) -> List[str]:
    return [term for group in groups for term in group]
