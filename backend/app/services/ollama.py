"""Minimal Ollama Cloud client for non-financial intelligence.

The model may classify an expense category or write a qualitative recap. Callers
validate every result and must remain usable when the provider is disabled, slow,
or returns malformed output.
"""

import json
import logging
import re
from typing import Any
from urllib import error, request

from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings
from app.domain.expenses import EXPENSE_CATEGORIES
from app.domain.group_icons import GROUP_ICON_EMOJIS

logger = logging.getLogger("splittogether.intelligence")

CATEGORY_PROMPT = """You classify a shared-expense description into exactly one category.
Choose only from this list: {categories}.
Return only a JSON object with this shape:
{{"category": "<category>", "confidence": 0.0}}
confidence must be between 0 and 1. Do not include amounts, calculations, explanations,
markdown, or any text outside the JSON object.
"""

GROUP_ICON_PROMPT = """You choose one emoji icon for a shared-expense group.
Pick the emoji that best matches the group name and description. Choose only from this
list: {emojis}.
Return only a JSON object with this shape:
{{"emoji": "<emoji>", "confidence": 0.0}}
confidence must be between 0 and 1. Return exactly one emoji from the list. Do not include
explanations, extra emojis, markdown, or any text outside the JSON object.
"""

RECAP_PROMPT = """You write a short recap for a shared-expense group.
Use only the supplied facts. Do not invent facts, amounts, counts, percentages, currency
values or financial advice.
Write two short sentences in {language}. Do not use digits, currency symbols, percentages,
markdown, bullet lists or emojis. Return only the narrative text.
"""


class CategorySuggestion(BaseModel):
    category: str
    confidence: float = Field(ge=0, le=1)


class GroupIconSuggestion(BaseModel):
    emoji: str = Field(min_length=1, max_length=32)
    confidence: float = Field(ge=0, le=1)


def _emoji_key(value: str) -> str:
    return value.replace("\ufe0f", "").strip()


_ALLOWED_ICONS = {_emoji_key(emoji): emoji for emoji in GROUP_ICON_EMOJIS}


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 3:
            cleaned = "\n".join(lines[1:-1]).strip()
        else:
            cleaned = cleaned.removeprefix("```json").removeprefix("```").strip()
            cleaned = cleaned.removesuffix("```").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Model response did not contain a JSON object.")
    payload = json.loads(cleaned[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("Model response JSON was not an object.")
    return payload


def _enabled(settings: Settings) -> bool:
    return bool(
        settings.intelligence_llm_enabled
        and settings.ollama_model
        and settings.ollama_api_key is not None
    )


def _chat(
    settings: Settings,
    system_prompt: str,
    user_payload: dict[str, Any],
) -> str:
    assert settings.ollama_model is not None
    assert settings.ollama_api_key is not None
    body = json.dumps(
        {
            "model": settings.ollama_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": json.dumps(user_payload, ensure_ascii=False),
                },
            ],
            "stream": False,
        }
    ).encode("utf-8")
    http_request = request.Request(
        f"{settings.ollama_base_url.rstrip('/')}/api/chat",
        data=body,
        headers={
            "Authorization": f"Bearer {settings.ollama_api_key.get_secret_value()}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with request.urlopen(
        http_request,
        timeout=settings.ollama_timeout_seconds,
    ) as response:
        payload = json.loads(response.read(16_384))
    message = payload.get("message") if isinstance(payload, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Ollama response did not contain message content.")
    return content


class OllamaCategorySuggester:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return _enabled(self.settings)

    def suggest(self, description: str) -> CategorySuggestion | None:
        if not self.enabled:
            return None
        try:
            content = _chat(
                self.settings,
                CATEGORY_PROMPT.format(categories=", ".join(sorted(EXPENSE_CATEGORIES))),
                {"description": description},
            )
            candidate = CategorySuggestion.model_validate(_extract_json(content))
            if candidate.category not in EXPENSE_CATEGORIES or candidate.confidence < 0.5:
                return None
            return candidate
        except (
            error.HTTPError,
            error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            ValidationError,
            ValueError,
            TypeError,
        ) as exc:
            # Never log the description or prompt; only the failure class.
            logger.warning("Ollama category suggestion unavailable: %s", type(exc).__name__)
            return None


class OllamaGroupIconSuggester:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return _enabled(self.settings)

    def suggest(self, name: str, description: str | None = None) -> GroupIconSuggestion | None:
        if not self.enabled:
            return None
        try:
            content = _chat(
                self.settings,
                GROUP_ICON_PROMPT.format(emojis=" ".join(GROUP_ICON_EMOJIS)),
                {"name": name, "description": description or ""},
            )
            candidate = GroupIconSuggestion.model_validate(_extract_json(content))
            emoji = _ALLOWED_ICONS.get(_emoji_key(candidate.emoji))
            if emoji is None or candidate.confidence < 0.4:
                return None
            return GroupIconSuggestion(emoji=emoji, confidence=candidate.confidence)
        except (
            error.HTTPError,
            error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            ValidationError,
            ValueError,
            TypeError,
        ) as exc:
            # Never log the group name, description or prompt; only the failure class.
            logger.warning("Ollama group icon suggestion unavailable: %s", type(exc).__name__)
            return None


class OllamaRecapSuggester:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return _enabled(self.settings)

    def suggest(self, facts: dict[str, Any], language: str) -> str | None:
        if not self.enabled:
            return None
        language_name = "Latin American Spanish" if language == "es" else "English"
        try:
            content = _chat(
                self.settings,
                RECAP_PROMPT.format(language=language_name),
                facts,
            )
            narrative = re.sub(r"\s+", " ", content.strip()).strip('"').strip()
            if not 20 <= len(narrative) <= 400:
                return None
            if re.search(r"\d", narrative):
                return None
            if any(symbol in narrative for symbol in ("€", "$", "£", "%")):
                return None
            if any(marker in narrative for marker in ("```", "#", "*", "\n")):
                return None
            return narrative
        except (
            error.HTTPError,
            error.URLError,
            TimeoutError,
            json.JSONDecodeError,
            ValueError,
            TypeError,
        ) as exc:
            # Never log group facts or prompts; only the failure class.
            logger.warning("Ollama recap unavailable: %s", type(exc).__name__)
            return None
