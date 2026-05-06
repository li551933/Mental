"""Mock multi-agent analysis pipeline for the first Mental OS version."""

from datetime import datetime
from typing import List, Optional, TypedDict

from mental_os.agents import MentalAgentPipeline
from mental_os.config import Settings, get_settings
from mental_os.llm import build_llm_client
from mental_os.models import AnalyzeResponse, RiskLevel, SafetySignal
from mental_os.safety import assess_safety, is_high_risk
from mental_os.schema import validate_analysis_response


class MockContext(TypedDict):
    event: str
    cognitions: List[str]
    emotions: List[str]
    cognitive_biases: List[str]
    deep_needs: List[str]
    pattern_tags: List[str]
    core_insight: str
    actions: List[str]


def analyze_text(raw_input: str, ai_mode: Optional[str] = None, settings: Optional[Settings] = None) -> AnalyzeResponse:
    text = raw_input.strip()
    runtime_settings = settings or get_settings()
    mode = (ai_mode or runtime_settings.ai_mode).strip().lower()

    if mode == "mock":
        return _mock_analyze_text(text)
    if mode != "live":
        raise ValueError("MENTAL_OS_AI_MODE 只能是 live 或 mock。")

    pipeline = MentalAgentPipeline(build_llm_client(runtime_settings))
    signal = pipeline.assess_safety(text)

    if is_high_risk(signal["risk_level"]):
        return _safety_response(signal)

    agent_result = pipeline.analyze(text, signal)
    payload: AnalyzeResponse = {
        "mode": "analysis",
        "risk_level": signal["risk_level"],
        "event": agent_result["event"],
        "cognitions": agent_result["cognitions"],
        "emotions": agent_result["emotions"],
        "emotion_score": agent_result["emotion_score"],
        "cognitive_biases": agent_result["cognitive_biases"],
        "deep_needs": agent_result["deep_needs"],
        "pattern_tags": agent_result["pattern_tags"],
        "core_insight": agent_result["core_insight"],
        "actions": agent_result["actions"],
        "support_resources": [],
        "created_at": _now_iso(),
    }
    return validate_analysis_response(payload)


def _mock_analyze_text(text: str) -> AnalyzeResponse:
    signal = assess_safety(text)

    if is_high_risk(signal["risk_level"]):
        return _safety_response(signal)

    return _analysis_response(text, signal["risk_level"])


def _analysis_response(text: str, risk_level: RiskLevel) -> AnalyzeResponse:
    context = _infer_context(text)
    emotion_score = 7 if risk_level == "medium" else 6

    payload: AnalyzeResponse = {
        "mode": "analysis",
        "risk_level": risk_level,
        "event": context["event"],
        "cognitions": context["cognitions"],
        "emotions": context["emotions"],
        "emotion_score": emotion_score,
        "cognitive_biases": context["cognitive_biases"],
        "deep_needs": context["deep_needs"],
        "pattern_tags": context["pattern_tags"],
        "core_insight": context["core_insight"],
        "actions": context["actions"],
        "support_resources": [],
        "created_at": _now_iso(),
    }
    return validate_analysis_response(payload)


def _safety_response(signal: SafetySignal) -> AnalyzeResponse:
    risk_level = signal["risk_level"]
    payload: AnalyzeResponse = {
        "mode": "safety",
        "risk_level": risk_level,
        "event": "你正在描述一个需要先保障安全的处境。",
        "cognitions": [],
        "emotions": ["痛苦", "害怕", "孤立无援"],
        "emotion_score": 10 if risk_level == "crisis" else 9,
        "cognitive_biases": [],
        "deep_needs": ["安全", "被看见", "立即支持"],
        "pattern_tags": [],
        "core_insight": "这类内容不适合继续做普通心理分析。此刻最重要的不是解释原因，而是让你尽快回到有人支持、能降低危险的环境里。",
        "actions": [
            "如果你正处在即时危险中，请立刻联系当地紧急服务或前往最近的安全地点。",
            "现在先把可能造成伤害的物品移到够不到的位置，或请身边可信赖的人代为保管。",
            "把这句话发给一个真实的人：我现在不安全，需要你马上陪我一下。",
        ],
        "support_resources": [
            "联系当地紧急服务、医院急诊或警方。",
            "联系身边可信赖的家人、朋友、老师、同事或社区工作人员。",
            "如果你已有心理咨询师、医生或学校/单位支持人员，请优先联系他们。",
        ],
        "created_at": _now_iso(),
    }
    return validate_analysis_response(payload)


def _infer_context(text: str) -> MockContext:
    lower = text.lower()

    if any(term in text for term in ("同事", "老板", "领导", "工作", "项目", "绩效")):
        return {
            "event": "你像是在工作评价或协作反馈里感到被否定。",
            "cognitions": ["是不是我做得还不够好", "别人是不是已经对我失望了"],
            "emotions": ["焦虑", "委屈", "羞耻"],
            "cognitive_biases": ["过度归因", "读心术"],
            "deep_needs": ["被认可", "确定感", "边界感"],
            "pattern_tags": ["评价敏感", "自我否定"],
            "core_insight": "难受的可能不只是这次反馈，而是它碰到了你对自我价值是否稳定的担心。",
            "actions": [
                "把这件事拆成两列：左边写可验证事实，右边写你的猜测。",
                "今天先不急着解释自己，记录身体最紧的位置，并做 3 分钟缓慢呼气。",
                "明天只确认一个具体问题：这次反馈最希望我调整哪一部分？",
            ],
        }

    if any(term in text for term in ("伴侣", "恋人", "男朋友", "女朋友", "分手", "关系", "朋友")):
        return {
            "event": "你像是在一段关系里感到不确定、被拉远或没有被好好回应。",
            "cognitions": ["是不是我不重要", "如果我不主动，关系就会断掉"],
            "emotions": ["失落", "不安", "委屈"],
            "cognitive_biases": ["读心术", "非黑即白"],
            "deep_needs": ["稳定回应", "被珍惜", "情感安全"],
            "pattern_tags": ["关系追逃循环", "讨好模式"],
            "core_insight": "你真正想确认的也许不是谁对谁错，而是这段关系里你是否能安心地表达需要。",
            "actions": [
                "写下你希望对方回应的一个具体行为，不评价人格，只写行为。",
                "今天暂停反复查看消息 30 分钟，把注意力放回一件可完成的小事。",
                "用一句中性表达整理需求：我需要更明确地知道我们接下来怎么安排。",
            ],
        }

    if any(term in text for term in ("拖延", "学不进去", "考试", "作业", "任务", "deadline", "ddl")) or "deadline" in lower:
        return {
            "event": "你像是在压力任务前卡住了，越想做好越难开始。",
            "cognitions": ["如果不能做好，就不如先别开始", "我是不是太差劲了"],
            "emotions": ["焦虑", "内疚", "疲惫"],
            "cognitive_biases": ["灾难化", "应该化思维"],
            "deep_needs": ["可控感", "允许不完美", "恢复节奏"],
            "pattern_tags": ["拖延模式", "自我否定循环"],
            "core_insight": "拖延未必是懒，可能是你把开始和证明自己绑得太紧了。",
            "actions": [
                "把任务切成 10 分钟内能完成的第一步，只做打开材料和列 3 个要点。",
                "给今天设一个低到不会失败的完成标准，而不是理想标准。",
                "完成后记录一句：我已经重新进入轨道，而不是评价结果好坏。",
            ],
        }

    return {
        "event": "你正在经历一段让自己反复消耗、难以快速放下的困扰。",
        "cognitions": ["是不是我哪里做错了", "这件事会不会一直影响我"],
        "emotions": ["焦虑", "委屈", "疲惫"],
        "cognitive_biases": ["情绪推理", "过度归因"],
        "deep_needs": ["被理解", "安全感", "重新掌控"],
        "pattern_tags": ["评价敏感", "反复内耗"],
        "core_insight": "你现在需要的可能不是立刻说服自己没事，而是先把事实、感受和需要分开放回各自的位置。",
        "actions": [
            "用三句话写下：发生了什么、我感到了什么、我现在最需要什么。",
            "把今天必须处理的事缩小到一个 15 分钟内可完成的动作。",
            "睡前不要继续复盘对错，只记录一个明天可以验证的小问题。",
        ],
    }


def _now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"
