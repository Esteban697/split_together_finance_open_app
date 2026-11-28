from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class Principal:
    """Identity claims extracted from a verified access token."""

    subject: str
    email: str | None
    display_name: str | None
    provider: Literal["dev", "firebase"]


def display_name_from_claims(payload: dict[str, Any]) -> str | None:
    candidates: list[Any] = []
    metadata = payload.get("user_metadata")
    if isinstance(metadata, dict):
        candidates.append(metadata.get("full_name"))
        candidates.append(metadata.get("name"))
    candidates.append(payload.get("name"))

    for candidate in candidates:
        if isinstance(candidate, str):
            cleaned = candidate.strip()
            if cleaned:
                return cleaned[:100]
    return None
