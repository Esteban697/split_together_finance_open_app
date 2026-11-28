from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.firebase import FirebaseTokenVerifier
from app.auth.jwt import TokenVerifier
from app.core.config import get_settings
from app.core.errors import UnauthorizedError
from app.db.session import get_session
from app.models import User
from app.services.users import upsert_firebase_user, upsert_user

_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="UserJWT",
    description="Firebase ID token (or a local development token).",
)

Verifier = TokenVerifier | FirebaseTokenVerifier


@lru_cache
def get_token_verifier() -> Verifier:
    settings = get_settings()
    if settings.auth_mode == "firebase":
        if settings.firebase_project_id is None:  # guarded by Settings validation
            raise RuntimeError("FIREBASE_PROJECT_ID is required for Firebase auth.")
        return FirebaseTokenVerifier(
            settings.firebase_project_id,
            settings.auth_leeway_seconds,
        )
    return TokenVerifier(settings)


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
    verifier: Annotated[Verifier, Depends(get_token_verifier)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing bearer token.")

    principal = verifier.verify(credentials.credentials)

    if principal.provider == "firebase":
        return upsert_firebase_user(
            session,
            principal.subject,
            email=principal.email,
            display_name=principal.display_name,
        )

    try:
        user_id = UUID(principal.subject)
    except ValueError as exc:
        raise UnauthorizedError(
            "Token subject is not a valid user id.", code="INVALID_TOKEN"
        ) from exc

    return upsert_user(
        session,
        user_id,
        email=principal.email,
        display_name=principal.display_name,
    )


CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_session)]
