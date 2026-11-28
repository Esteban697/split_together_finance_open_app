from dataclasses import dataclass
from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import UnauthorizedError


@dataclass(frozen=True)
class Principal:
    """Identity claims extracted from a verified access token."""

    subject: str
    email: str | None
    display_name: str | None


def _display_name_from_claims(payload: dict[str, Any]) -> str | None:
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


class TokenVerifier:
    """Verifies HS256 secrets (local dev) or asymmetric JWKS keys (Supabase)."""

    def __init__(self, settings: Settings) -> None:
        self._issuer = settings.auth_issuer
        self._audience = settings.auth_audience
        self._leeway = settings.auth_leeway_seconds
        self._secret = (
            settings.auth_jwt_secret.get_secret_value()
            if settings.auth_jwt_secret is not None
            else None
        )
        self._jwks_client: PyJWKClient | None = None
        if settings.auth_jwks_url is not None:
            self._jwks_client = PyJWKClient(
                str(settings.auth_jwks_url),
                cache_keys=True,
                lifespan=300,
                timeout=5,
            )

    def verify(self, token: str) -> Principal:
        try:
            if self._jwks_client is not None:
                signing_key: Any = self._jwks_client.get_signing_key_from_jwt(token).key
                algorithms = ["ES256", "RS256"]
            else:
                signing_key = self._secret
                algorithms = ["HS256"]

            payload: dict[str, Any] = jwt.decode(
                token,
                signing_key,
                algorithms=algorithms,
                audience=self._audience,
                issuer=self._issuer,
                leeway=self._leeway,
                options={"require": ["sub", "exp", "iss", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired token.", code="INVALID_TOKEN") from exc

        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject:
            raise UnauthorizedError("Token is missing a subject.", code="INVALID_TOKEN")

        email = payload.get("email")
        return Principal(
            subject=subject,
            email=email if isinstance(email, str) else None,
            display_name=_display_name_from_claims(payload),
        )
