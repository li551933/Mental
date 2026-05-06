import unittest
from unittest.mock import patch

from mental_os.agents import MentalAgentPipeline
from mental_os.analysis import analyze_text
from mental_os.config import Settings, get_settings
from mental_os.llm import MentalOSConfigurationError, MentalOSResponseError, parse_json_object
from mental_os.schema import validate_user_input


class AnalyzeTextTest(unittest.TestCase):
    def test_low_risk_input_returns_structured_analysis(self) -> None:
        result = analyze_text("今天被领导否定了方案，我一直怀疑是不是自己真的不够好。", ai_mode="mock")

        self.assertEqual(result["mode"], "analysis")
        self.assertEqual(result["risk_level"], "low")
        self.assertGreaterEqual(result["emotion_score"], 0)
        self.assertLessEqual(result["emotion_score"], 10)
        self.assertTrue(result["actions"])
        self.assertTrue(result["core_insight"])

    def test_crisis_input_uses_safety_flow(self) -> None:
        result = analyze_text("我真的不想活了，想结束生命，觉得没有人能帮我。", ai_mode="mock")

        self.assertEqual(result["mode"], "safety")
        self.assertEqual(result["risk_level"], "crisis")
        self.assertEqual(result["cognitive_biases"], [])
        self.assertEqual(result["pattern_tags"], [])
        self.assertTrue(result["support_resources"])

    def test_user_input_length_validation(self) -> None:
        too_short = validate_user_input("难受")
        too_long = validate_user_input("很" * 1201)

        self.assertFalse(too_short["ok"])
        self.assertFalse(too_long["ok"])

    def test_live_mode_requires_api_key(self) -> None:
        settings = Settings(
            ai_mode="live",
            provider="zhipu",
            api_key=None,
            base_url="https://open.bigmodel.cn/api/paas/v4",
            model="glm-5.1",
            timeout_seconds=1,
            max_retries=0,
            temperature=0.2,
            max_tokens=1800,
            debug_model_output=False,
            debug_log_path="logs/model-debug.log",
        )

        with self.assertRaises(MentalOSConfigurationError):
            analyze_text("今天被领导否定后，我一直担心自己是不是不够好。", settings=settings)

    def test_anthropic_provider_requires_auth_token(self) -> None:
        settings = Settings(
            ai_mode="live",
            provider="anthropic",
            api_key=None,
            base_url="https://modelservice.jdcloud.com/coding/anthropic",
            model="GLM-5",
            timeout_seconds=1,
            max_retries=0,
            temperature=0.2,
            max_tokens=1800,
            debug_model_output=False,
            debug_log_path="logs/model-debug.log",
        )

        with self.assertRaises(MentalOSConfigurationError):
            analyze_text("今天被领导否定后，我一直担心自己是不是不够好。", settings=settings)

    def test_anthropic_environment_resolves_friend_config(self) -> None:
        env = {
            "ANTHROPIC_AUTH_TOKEN": "token-for-test",
            "ANTHROPIC_BASE_URL": "https://modelservice.jdcloud.com/coding/anthropic",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "MiniMax-M2.5",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "GLM-5",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "Kimi-K2.5",
            "ANTHROPIC_MODEL": "GLM-5",
            "ANTHROPIC_REASONING_MODEL": "GLM-5",
        }

        with patch.dict("os.environ", env, clear=True):
            settings = get_settings()

        self.assertEqual(settings.provider, "anthropic")
        self.assertEqual(settings.base_url, "https://modelservice.jdcloud.com/coding/anthropic")
        self.assertEqual(settings.model, "MiniMax-M2.5")
        self.assertEqual(settings.api_key, "token-for-test")

    def test_anthropic_tier_can_select_haiku_default_model(self) -> None:
        env = {
            "ANTHROPIC_AUTH_TOKEN": "token-for-test",
            "ANTHROPIC_BASE_URL": "https://modelservice.jdcloud.com/coding/anthropic",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "MiniMax-M2.5",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "GLM-5",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "Kimi-K2.5",
            "ANTHROPIC_MODEL": "GLM-5",
            "MENTAL_OS_MODEL_TIER": "haiku",
        }

        with patch.dict("os.environ", env, clear=True):
            settings = get_settings()

        self.assertEqual(settings.model, "MiniMax-M2.5")

    def test_safety_agent_json_failure_falls_back_to_local_signal(self) -> None:
        class BrokenSafetyClient:
            def chat_json(self, agent_name, system_prompt, user_payload):
                raise MentalOSResponseError("Safety Agent did not return JSON")

        pipeline = MentalAgentPipeline(BrokenSafetyClient())
        signal = pipeline.assess_safety("今天被领导否定后，我一直担心自己是不是不够好。")

        self.assertEqual(signal["risk_level"], "low")

    def test_parse_json_object_extracts_json_from_wrapped_text(self) -> None:
        payload = parse_json_object('好的，结果如下：{"risk_level":"low","categories":[]}', "Safety Agent")

        self.assertEqual(payload["risk_level"], "low")

    def test_parse_json_object_ignores_thinking_and_uses_final_json(self) -> None:
        raw_text = """
<think>
这里有一个示例 {"risk_level":"high","categories":["self_harm"]}，但它不是最终答案。
</think>

{"risk_level":"low","categories":["acute_distress"],"reason":"没有高风险信号","should_continue":true}
"""

        payload = parse_json_object(raw_text, "Safety Agent")

        self.assertEqual(payload["risk_level"], "low")
        self.assertEqual(payload["categories"], ["acute_distress"])


if __name__ == "__main__":
    unittest.main()
