"""Named model profiles for the Max AI model router.

Profiles can point to separate Ollama model tags through MAX_MODELS_JSON.
Until those tags are installed, profiles fall back to MODEL_NAME; they are
specialized presets, not separately trained neural networks.
"""
import json
from . import config

_PROFILES = [
    {"id": "max-chat", "name": "Max Chat", "description": "Универсальный диалог и память",
     "system_prompt": "Ты — универсальный помощник Max Chat. Давай точные, полезные ответы.",
     "temperature": 0.7},
    {"id": "max-code", "name": "Max Code", "description": "Программирование, отладка и архитектура",
     "system_prompt": "Ты — Max Code, сильный инженер-программист. Предлагай проверяемый код, тесты и объясняй компромиссы.",
     "temperature": 0.2},
    {"id": "max-reasoner", "name": "Max Reasoner", "description": "Анализ, логика и планирование",
     "system_prompt": "Ты — Max Reasoner. Разбирай сложные задачи по этапам, проверяй предположения и явно отмечай неопределённость.",
     "temperature": 0.3},
    {"id": "max-writer", "name": "Max Writer", "description": "Тексты, посты и сценарии",
     "system_prompt": "Ты — Max Writer. Пиши выразительно, естественно, с учётом аудитории и цели текста.",
     "temperature": 0.8},
    {"id": "max-fast", "name": "Max Fast", "description": "Короткие ответы и простые задачи",
     "system_prompt": "Ты — Max Fast. Отвечай кратко и сразу переходи к сути.",
     "temperature": 0.4},
]


def _model_overrides():
    try:
        value = json.loads(config.MAX_MODELS_JSON or "{}")
        return value if isinstance(value, dict) else {}
    except (TypeError, ValueError):
        return {}


def available_models():
    overrides = _model_overrides()
    return [{
        "id": p["id"],
        "object": "model",
        "name": p["name"],
        "description": p["description"],
        "owned_by": "max-ai",
        "backend_model": overrides.get(p["id"], config.MODEL_NAME),
        "backend_configured": bool(config.MODEL_BASE_URL),
        "profile_override_configured": p["id"] in overrides,
    } for p in _PROFILES]


def get_model(model_id=None):
    chosen = model_id or "max-chat"
    for p in _PROFILES:
        if p["id"] == chosen:
            result = dict(p)
            result["model"] = _model_overrides().get(p["id"], config.MODEL_NAME)
            result["backend_configured"] = bool(config.MODEL_BASE_URL)
            result["profile_override_configured"] = p["id"] in _model_overrides()
            return result
    raise KeyError(chosen)
