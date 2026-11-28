"""Mint a local development access token (HS256).

Usage (from backend/):
    uv run python -m scripts.mint_dev_token --name "Alex" --email alex@example.com

The token matches AUTH_ISSUER/AUTH_AUDIENCE/AUTH_JWT_SECRET and is only useful
against a local API configured with the development secret.
"""

import argparse
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from app.core.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Mint a SplitTogether development JWT.")
    parser.add_argument("--sub", type=UUID, default=uuid4(), help="User UUID.")
    parser.add_argument("--email", default="dev@example.com", help="User email.")
    parser.add_argument("--name", default="Dev User", help="Display name.")
    parser.add_argument("--hours", type=int, default=12, help="Token lifetime in hours.")
    args = parser.parse_args()

    settings = get_settings()
    if settings.auth_jwt_secret is None:
        raise SystemExit("AUTH_JWT_SECRET is not configured; this script only supports HS256.")

    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(args.sub),
            "iss": settings.auth_issuer,
            "aud": settings.auth_audience,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=args.hours)).timestamp()),
            "email": args.email,
            "user_metadata": {"full_name": args.name},
        },
        settings.auth_jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    print(token)


if __name__ == "__main__":
    main()
