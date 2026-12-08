"""Minimal Ollama Cloud client for non-financial expense classification.

The model is asked for a category and confidence only. Callers validate the
result against the application's category enum and must remain usable when the
provider is disabled, slow, or returns malformed output.
"""

import json
import logging
from typing import Any
from urllib import error, request

from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings
from app.domain.expenses import EXPENSE_CATEGORIES

logger = logging.getLogger("splittogether.intelligence")

PROMPT = """You classify a shared-expense description into exactly one category.
Choose only from this list: {categories}.
Return only a JSON object with this shape:
{{"category": "<category>", "confidence": 0.0}}
confidence must be between 0 and 1. Do not include amounts, calculations, explanations,
markdown, or any text outside the JSON object.
"""


class CategorySuggestion(BaseModel):
    category: str
    confidence: float = Field(ge=0, le=1)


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


class OllamaCategorySuggester:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.intelligence_llm_enabled
            and self.settings.ollama_model
            and self.settings.ollama_api_key is not None
        )

    def suggest(self, description: str) -> CategorySuggestion | None:
        if not self.enabled:
            return None
        try:
            content = self._chat(description)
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

    def _chat(self, description: str) -> str:
        settings = self.settings
        assert settings.ollama_model is not None
        assert settings.ollama_api_key is not None
        prompt = PROMPT.format(categories=", ".join(sorted(EXPENSE_CATEGORIES)))
        body = json.dumps(
            {
                "model": settings.ollama_model,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": json.dumps({"description": description})},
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
