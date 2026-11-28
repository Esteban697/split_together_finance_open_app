from typing import Any

import requests
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_firebase_token

from app.auth.principal import Principal, display_name_from_claims
from app.core.errors import ServiceUnavailableError, UnauthorizedError


class FirebaseTokenVerifier:
    """Verifies Firebase Authentication ID tokens with Google's public certificates."""

    def __init__(self, project_id: str, leeway_seconds: int = 30) -> None:
        self._project_id = project_id
        self._issuer = f"https://securetoken.google.com/{project_id}"
        self._leeway = leeway_seconds
        self._request = Request()

    def verify(self, token: str) -> Principal:
        try:
            claims: dict[str, Any] = verify_firebase_token(  # type: ignore[no-untyped-call]
                token,
                self._request,
                audience=self._project_id,
                clock_skew_in_seconds=self._leeway,
            )
        except (TransportError, requests.RequestException) as exc:
            raise ServiceUnavailableError(
                "Authentication verification is temporarily unavailable.",
                code="AUTH_UNAVAILABLE",
            ) from exc
        except (ValueError, GoogleAuthError) as exc:
            raise UnauthorizedError("Invalid or expired token.", code="INVALID_TOKEN") from exc

        if claims.get("iss") != self._issuer:
            raise UnauthorizedError("Invalid token issuer.", code="INVALID_TOKEN")

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise UnauthorizedError("Token is missing a subject.", code="INVALID_TOKEN")

        email = claims.get("email")
        return Principal(
            subject=subject,
            email=email if isinstance(email, str) else None,
            display_name=display_name_from_claims(claims),
            provider="firebase",
        )
