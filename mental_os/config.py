"""Runtime configuration for Mental OS."""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping
from typing import Optional


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT_DIR / "config" / "model.json"
LOCAL_CONFIG_PATH = ROOT_DIR / "config" / "model.local.json"


@dataclass(frozen=True)
class Settings:
    ai_mode: str
    provider: str
    api_key: Optional[str]
    base_url: str
    model: str
    timeout_seconds: int
    max_retries: int
    temperature: float
    max_tokens: int
    debug_model_output: bool
    debug_log_path: str


def get_settings() -> Settings:
    file_config = load_model_config()
    provider = _resolve_provider(file_config)
    return Settings(
        ai_mode=_setting("MENTAL_OS_AI_MODE", file_config, "live").strip().lower(),
        provider=provider,
        api_key=_resolve_api_key(provider, file_config),
        base_url=_resolve_base_url(provider, file_config),
        model=_resolve_model(provider, file_config),
        timeout_seconds=_env_int(
            "MENTAL_OS_TIMEOUT_SECONDS",
            _config_int(
                "MENTAL_OS_TIMEOUT_SECONDS",
                file_config,
                _env_int("ANTHROPIC_TIMEOUT_SECONDS" if provider == "anthropic" else "ZHIPU_TIMEOUT_SECONDS", 45),
            ),
        ),
        max_retries=_env_int(
            "MENTAL_OS_MAX_RETRIES",
            _config_int(
                "MENTAL_OS_MAX_RETRIES",
                file_config,
                _env_int("ANTHROPIC_MAX_RETRIES" if provider == "anthropic" else "ZHIPU_MAX_RETRIES", 2),
            ),
        ),
        temperature=_env_float(
            "MENTAL_OS_TEMPERATURE",
            _config_float(
                "MENTAL_OS_TEMPERATURE",
                file_config,
                _env_float("ANTHROPIC_TEMPERATURE" if provider == "anthropic" else "ZHIPU_TEMPERATURE", 0.2),
            ),
        ),
        max_tokens=_env_int(
            "MENTAL_OS_MAX_TOKENS",
            _config_int(
                "MENTAL_OS_MAX_TOKENS",
                file_config,
                _env_int("ANTHROPIC_MAX_TOKENS" if provider == "anthropic" else "ZHIPU_MAX_TOKENS", 1800),
            ),
        ),
        debug_model_output=_env_bool(
            "MENTAL_OS_DEBUG_MODEL_OUTPUT",
            _config_bool("MENTAL_OS_DEBUG_MODEL_OUTPUT", file_config, False),
        ),
        debug_log_path=_resolve_debug_log_path(file_config),
    )


def load_model_config() -> Dict[str, Any]:
    config = _read_json_config(DEFAULT_CONFIG_PATH)
    config_path = os.getenv("MENTAL_OS_CONFIG_PATH")
    if config_path:
        config = _deep_merge(config, _read_json_config(Path(config_path)))
    else:
        config = _deep_merge(config, _read_json_config(LOCAL_CONFIG_PATH))
    return config


def _resolve_provider(config: Mapping[str, Any]) -> str:
    explicit = _setting("MENTAL_OS_MODEL_PROVIDER", config, "")
    if explicit:
        return explicit.strip().lower()
    if (
        _setting("ANTHROPIC_BASE_URL", config, "")
        or _setting("ANTHROPIC_AUTH_TOKEN", config, "")
        or _setting("ANTHROPIC_MODEL", config, "")
    ):
        return "anthropic"
    return "zhipu"


def _resolve_api_key(provider: str, config: Mapping[str, Any]) -> Optional[str]:
    if provider == "anthropic":
        return _setting("ANTHROPIC_AUTH_TOKEN", config, "") or _setting("ANTHROPIC_API_KEY", config, "")
    return _setting("ZAI_API_KEY", config, "") or _setting("ZHIPU_API_KEY", config, "")


def _resolve_base_url(provider: str, config: Mapping[str, Any]) -> str:
    if provider == "anthropic":
        return _setting("ANTHROPIC_BASE_URL", config, "https://api.anthropic.com").rstrip("/")
    return _setting("ZHIPU_BASE_URL", config, "https://open.bigmodel.cn/api/paas/v4").rstrip("/")


def _resolve_model(provider: str, config: Mapping[str, Any]) -> str:
    if provider == "anthropic":
        env_tier = os.getenv("MENTAL_OS_MODEL_TIER") or os.getenv("ANTHROPIC_MODEL_TIER")
        if env_tier:
            return _anthropic_tier_model(env_tier, config)

        config_model = config.get("model")
        if isinstance(config_model, str) and config_model.strip().lower() in {"haiku", "sonnet", "opus"}:
            return _anthropic_tier_model(config_model, config)

        tier_override = _setting("MENTAL_OS_MODEL_TIER", config, "") or _setting("ANTHROPIC_MODEL_TIER", config, "")
        if tier_override:
            return _anthropic_tier_model(tier_override, config)

        direct_model = _setting("ANTHROPIC_MODEL", config, "") or _setting("ANTHROPIC_REASONING_MODEL", config, "")
        if direct_model:
            if direct_model.strip().lower() in {"haiku", "sonnet", "opus"}:
                return _anthropic_tier_model(direct_model, config)
            return direct_model

        return _anthropic_tier_model(_config_model_tier(config, "opus"), config)

    return _setting("ZHIPU_MODEL", config, "glm-5.1")


def _anthropic_tier_model(tier: str, config: Mapping[str, Any]) -> str:
    normalized = tier.strip().lower()
    if normalized == "haiku":
        return _setting("ANTHROPIC_DEFAULT_HAIKU_MODEL", config, "MiniMax-M2.5")
    if normalized == "sonnet":
        return _setting("ANTHROPIC_DEFAULT_SONNET_MODEL", config, "Kimi-K2.5")
    return _setting("ANTHROPIC_DEFAULT_OPUS_MODEL", config, "GLM-5")


def _setting(name: str, config: Mapping[str, Any], default: str) -> str:
    env_value = os.getenv(name)
    if env_value is not None:
        return env_value

    config_env = config.get("env")
    if isinstance(config_env, Mapping):
        value = config_env.get(name)
        if isinstance(value, str):
            return value
        if value is not None:
            return str(value)
    return default


def _config_model_tier(config: Mapping[str, Any], default: str) -> str:
    value = os.getenv("MENTAL_OS_MODEL") or os.getenv("ANTHROPIC_MODEL_TIER")
    if value:
        return value
    config_value = config.get("model")
    if isinstance(config_value, str):
        return config_value
    return default


def _config_int(name: str, config: Mapping[str, Any], default: int) -> int:
    value = _setting(name, config, "")
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _config_float(name: str, config: Mapping[str, Any], default: float) -> float:
    value = _setting(name, config, "")
    if not value:
        return default


def _config_bool(name: str, config: Mapping[str, Any], default: bool) -> bool:
    value = _setting(name, config, "")
    if not value:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_debug_log_path(config: Mapping[str, Any]) -> str:
    value = _setting("MENTAL_OS_MODEL_LOG_PATH", config, "logs/model-debug.log")
    path = Path(value)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return str(path)
    try:
        return float(value)
    except ValueError:
        return default


def _read_json_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8-sig") as file:
        payload = json.load(file)
    if not isinstance(payload, dict):
        raise ValueError(str(path) + " must contain a JSON object.")
    return payload


def _deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    merged: Dict[str, Any] = dict(base)
    for key, value in override.items():
        original = merged.get(key)
        if isinstance(original, Mapping) and isinstance(value, Mapping):
            merged[key] = _deep_merge(original, value)
        else:
            merged[key] = value
    return merged


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default
