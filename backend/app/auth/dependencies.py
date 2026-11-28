from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.jwt import TokenVerifier
from app.core.config import get_settings
from app.core.errors import UnauthorizedError
from app.db.session import get_session
from app.models import User
from app.services.users import upsert_user

_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="UserJWT",
    description="Supabase access token (or a local development token).",
)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    return TokenVerifier(get_settings())


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session)],
    verifier: Annotated[TokenVerifier, Depends(get_token_verifier)],
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing bearer token.")

    principal = verifier.verify(credentials.credentials)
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
