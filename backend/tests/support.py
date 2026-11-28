from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple
from uuid import UUID

import jwt

TEST_ISSUER = "splittogether-test"
TEST_AUDIENCE = "splittogether-test"
TEST_SECRET = "test-secret-for-splittogether-api-tests-0123456789"


class ApiUser(NamedTuple):
    id: UUID
    headers: dict[str, str]


def mint_token(
    subject: str | None,
    *,
    email: str = "alex@example.com",
    name: str = "Alex",
    expires_in: timedelta = timedelta(hours=1),
    issuer: str = TEST_ISSUER,
    audience: str = TEST_AUDIENCE,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "iss": issuer,
        "aud": audience,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_in).timestamp()),
        "email": email,
        "user_metadata": {"full_name": name},
    }
    if subject is not None:
        payload["sub"] = subject
    return jwt.encode(payload, TEST_SECRET, algorithm="HS256")
