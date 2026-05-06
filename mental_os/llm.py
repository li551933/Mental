"""LLM clients with JSON-only response handling."""

from datetime import datetime
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Mapping, Optional, Protocol

from mental_os.config import Settings


class MentalOSLLMError(RuntimeError):
    """Base error for live model failures."""


class MentalOSConfigurationError(MentalOSLLMError):
    """Raised when live model configuration is incomplete."""


class MentalOSResponseError(MentalOSLLMError):
    """Raised when the model response cannot be used safely."""


class ChatJsonClient(Protocol):
    def chat_json(self, agent_name: str, system_prompt: str, user_payload: Mapping[str, Any]) -> Dict[str, Any]:
        ...


def build_llm_client(settings: Settings) -> ChatJsonClient:
    if settings.provider in {"anthropic", "anthropic-compatible"}:
        return AnthropicCompatibleClient(settings)
    if settings.provider in {"zhipu", "bigmodel"}:
        return BigModelClient(settings)
    raise MentalOSConfigurationError("MENTAL_OS_MODEL_PROVIDER 只能是 anthropic 或 zhipu。")


class BigModelClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.api_key:
            raise MentalOSConfigurationError(
                "缺少智谱 API Key。请设置 ZAI_API_KEY，或临时设置 MENTAL_OS_AI_MODE=mock 进入开发模式。"
            )
        self._settings = settings

    def chat_json(self, agent_name: str, system_prompt: str, user_payload: Mapping[str, Any]) -> Dict[str, Any]:
        raw_text = self.chat_text(agent_name, system_prompt, user_payload)
        try:
            return parse_json_object(raw_text, agent_name)
        except MentalOSResponseError:
            repaired_text = self.chat_text(
                agent_name,
                JSON_REPAIR_PROMPT,
                {
                    "agent_name": agent_name,
                    "original_system_prompt": system_prompt,
                    "original_user_payload": user_payload,
                    "invalid_model_output": raw_text,
                },
            )
            return parse_json_object(repaired_text, agent_name)

    def chat_text(self, agent_name: str, system_prompt: str, user_payload: Mapping[str, Any]) -> str:
        body = {
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(user_payload, ensure_ascii=False),
                },
            ],
            "temperature": self._settings.temperature,
            "stream": False,
            "thinking": {"type": "disabled"},
            "response_format": {"type": "json_object"},
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self._settings.base_url + "/chat/completions",
            data=data,
            headers={
                "Authorization": "Bearer " + self._settings.api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )

        last_error: Optional[Exception] = None
        for attempt in range(self._settings.max_retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self._settings.timeout_seconds) as response:
                    raw_response = response.read().decode("utf-8")
                    payload = json.loads(raw_response)
                content = _extract_message_content(payload, agent_name)
                _debug_model_response(self._settings, agent_name, raw_response, content)
                return content
            except urllib.error.HTTPError as exc:
                last_error = exc
                _debug_http_error(self._settings, agent_name, exc)
                if exc.code < 500 and exc.code != 429:
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, MentalOSResponseError) as exc:
                last_error = exc

            if attempt < self._settings.max_retries:
                time.sleep(0.5 * (attempt + 1))

        raise MentalOSLLMError(f"{agent_name} 调用智谱模型失败，请稍后重试。") from last_error


class AnthropicCompatibleClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.api_key:
            raise MentalOSConfigurationError(
                "缺少 ANTHROPIC_AUTH_TOKEN。请配置你朋友提供的模型服务 token，或临时设置 MENTAL_OS_AI_MODE=mock。"
            )
        self._settings = settings

    def chat_json(self, agent_name: str, system_prompt: str, user_payload: Mapping[str, Any]) -> Dict[str, Any]:
        raw_text = self.chat_text(agent_name, system_prompt, user_payload)
        try:
            return parse_json_object(raw_text, agent_name)
        except MentalOSResponseError:
            repaired_text = self.chat_text(
                agent_name,
                JSON_REPAIR_PROMPT,
                {
                    "agent_name": agent_name,
                    "original_system_prompt": system_prompt,
                    "original_user_payload": user_payload,
                    "invalid_model_output": raw_text,
                },
            )
            return parse_json_object(repaired_text, agent_name)

    def chat_text(self, agent_name: str, system_prompt: str, user_payload: Mapping[str, Any]) -> str:
        body = {
            "model": self._settings.model,
            "system": system_prompt,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(user_payload, ensure_ascii=False),
                        }
                    ],
                }
            ],
            "max_tokens": self._settings.max_tokens,
            "temperature": self._settings.temperature,
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            _anthropic_messages_url(self._settings.base_url),
            data=data,
            headers={
                "Authorization": "Bearer " + self._settings.api_key,
                "x-api-key": self._settings.api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        last_error: Optional[Exception] = None
        for attempt in range(self._settings.max_retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self._settings.timeout_seconds) as response:
                    raw_response = response.read().decode("utf-8")
                    payload = json.loads(raw_response)
                content = _extract_anthropic_message_content(payload, agent_name)
                _debug_model_response(self._settings, agent_name, raw_response, content)
                return content
            except urllib.error.HTTPError as exc:
                last_error = exc
                _debug_http_error(self._settings, agent_name, exc)
                if exc.code < 500 and exc.code != 429:
                    break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, MentalOSResponseError) as exc:
                last_error = exc

            if attempt < self._settings.max_retries:
                time.sleep(0.5 * (attempt + 1))

        raise MentalOSLLMError(f"{agent_name} 调用 Anthropic-compatible 模型失败，请稍后重试。") from last_error


def parse_json_object(raw_text: str, agent_name: str) -> Dict[str, Any]:
    text = _strip_model_thinking(raw_text).strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()

    for candidate in _json_object_candidates(text):
        try:
            payload = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict):
            return payload

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MentalOSResponseError(f"{agent_name} 返回的 JSON 无法解析。") from exc
    if not isinstance(payload, dict):
        raise MentalOSResponseError(f"{agent_name} 返回的 JSON 不是对象。")
    return payload


def _strip_model_thinking(text: str) -> str:
    without_xml_thinking = re.sub(r"<think>.*?</think>", "", text, flags=re.IGNORECASE | re.DOTALL)
    without_markdown_thinking = re.sub(
        r"```think.*?```",
        "",
        without_xml_thinking,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return without_markdown_thinking


def _json_object_candidates(text: str) -> List[str]:
    spans: List[tuple[int, int]] = []
    stack: List[int] = []
    in_string = False
    escape = False

    for index, char in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            stack.append(index)
        elif char == "}" and stack:
            start = stack.pop()
            if not stack:
                spans.append((start, index + 1))

    return [text[start:end] for start, end in reversed(spans)]


JSON_REPAIR_PROMPT = """
你是 Mental OS 的 JSON 修复器。
你的任务是把模型上一次输出修复为符合原智能体要求的 JSON 对象。
只输出 JSON 对象，不要 Markdown，不要解释，不要寒暄。
第一个字符必须是 {，最后一个字符必须是 }。
如果原输出无法使用，请根据 original_user_payload 和 original_system_prompt 生成一个保守、合规、非诊断的 JSON 对象。
""".strip()


def _extract_message_content(payload: Mapping[str, Any], agent_name: str) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise MentalOSResponseError(f"{agent_name} 响应缺少 choices。")

    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        raise MentalOSResponseError(f"{agent_name} 响应 choice 格式不正确。")

    message = first_choice.get("message")
    if not isinstance(message, dict):
        raise MentalOSResponseError(f"{agent_name} 响应缺少 message。")

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise MentalOSResponseError(f"{agent_name} 响应内容为空。")
    return content


def _extract_anthropic_message_content(payload: Mapping[str, Any], agent_name: str) -> str:
    content = payload.get("content")
    if isinstance(content, str) and content.strip():
        return content

    if isinstance(content, list):
        text_parts = []
        for block in content:
            if isinstance(block, dict):
                text = block.get("text")
                if isinstance(text, str) and text.strip():
                    text_parts.append(text)
        joined = "\n".join(text_parts).strip()
        if joined:
            return joined

    completion = payload.get("completion")
    if isinstance(completion, str) and completion.strip():
        return completion

    if "choices" in payload:
        return _extract_message_content(payload, agent_name)

    raise MentalOSResponseError(f"{agent_name} 响应内容为空。")


def _anthropic_messages_url(base_url: str) -> str:
    if base_url.endswith("/v1"):
        return base_url + "/messages"
    return base_url + "/v1/messages"


def _debug_model_response(settings: Settings, agent_name: str, raw_response: str, extracted_content: str) -> None:
    if not settings.debug_model_output:
        return

    message = "\n".join(
        [
            _debug_header(settings, agent_name, "response"),
            "[raw_response]",
            raw_response,
            "[extracted_content]",
            extracted_content,
            "",
        ]
    )
    _write_debug_message(settings, message)


def _debug_http_error(settings: Settings, agent_name: str, error: urllib.error.HTTPError) -> None:
    if not settings.debug_model_output:
        return

    try:
        body = error.read().decode("utf-8", errors="replace")
    except Exception:
        body = ""

    message = "\n".join(
        [
            _debug_header(settings, agent_name, "http_error"),
            f"status={error.code}",
            "[error_body]",
            body,
            "",
        ]
    )
    _write_debug_message(settings, message)


def _debug_header(settings: Settings, agent_name: str, event: str) -> str:
    return (
        f"[{datetime.utcnow().replace(microsecond=0).isoformat()}Z] "
        f"event={event} provider={settings.provider} model={settings.model} agent={agent_name}"
    )


def _write_debug_message(settings: Settings, message: str) -> None:
    try:
        print(message)
    except Exception:
        pass

    try:
        path = Path(settings.debug_log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(message)
            file.write("\n")
    except Exception:
        pass
