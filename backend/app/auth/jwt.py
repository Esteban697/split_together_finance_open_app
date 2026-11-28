from typing import Any

import jwt

from app.auth.principal import Principal, display_name_from_claims
from app.core.config import Settings
from app.core.errors import UnauthorizedError


class TokenVerifier:
    """Verifies local development HS256 tokens."""

    def __init__(self, settings: Settings) -> None:
        self._issuer = settings.auth_issuer
        self._audience = settings.auth_audience
        self._leeway = settings.auth_leeway_seconds
        if settings.auth_jwt_secret is None:
            raise RuntimeError("AUTH_JWT_SECRET is required for dev auth mode.")
        self._secret = settings.auth_jwt_secret.get_secret_value()

    def verify(self, token: str) -> Principal:
        try:
            payload: dict[str, Any] = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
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
            display_name=display_name_from_claims(payload),
            provider="dev",
        )
