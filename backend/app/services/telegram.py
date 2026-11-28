import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.db.base import utcnow
from app.models import TelegramLink, TelegramLinkToken, User
from app.schemas.telegram import TelegramLinkStatus


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def start_link(session: Session, user: User) -> tuple[str, datetime]:
    settings = get_settings()
    existing = session.scalar(
        select(TelegramLink).where(
            TelegramLink.user_id == user.id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if existing is not None:
        raise ConflictError(
            "This account is already linked to Telegram.",
            code="TELEGRAM_ALREADY_LINKED",
        )

    now = utcnow()
    pending = session.scalars(
        select(TelegramLinkToken).where(
            TelegramLinkToken.user_id == user.id,
            TelegramLinkToken.used_at.is_(None),
        )
    ).all()
    for token_row in pending:
        token_row.used_at = now

    token = secrets.token_urlsafe(24)
    link_token = TelegramLinkToken(
        user_id=user.id,
        token_hash=_hash_token(token),
        expires_at=now + timedelta(minutes=settings.telegram_link_token_expiry_minutes),
    )
    session.add(link_token)
    session.commit()
    session.refresh(link_token)
    return token, link_token.expires_at


def complete_link(
    session: Session,
    telegram_id: int,
    token: str,
) -> tuple[TelegramLink, User]:
    token_row = session.scalar(
        select(TelegramLinkToken)
        .where(TelegramLinkToken.token_hash == _hash_token(token))
        .with_for_update()
    )
    if token_row is None:
        raise NotFoundError("Link token not found.", code="LINK_TOKEN_NOT_FOUND")

    now = utcnow()
    if token_row.used_at is not None:
        raise ConflictError("Link token was already used.", code="LINK_TOKEN_USED")
    if _as_utc(token_row.expires_at) <= now:
        raise ConflictError("Link token has expired.", code="LINK_TOKEN_EXPIRED")

    user = session.get(User, token_row.user_id)
    if user is None:
        raise NotFoundError("User not found.", code="USER_NOT_FOUND")

    telegram_taken = session.scalar(
        select(TelegramLink).where(
            TelegramLink.telegram_id == telegram_id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if telegram_taken is not None:
        raise ConflictError(
            "This Telegram account is already linked to a user.",
            code="TELEGRAM_ALREADY_LINKED",
        )
    user_taken = session.scalar(
        select(TelegramLink).where(
            TelegramLink.user_id == user.id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if user_taken is not None:
        raise ConflictError(
            "This account is already linked to Telegram.",
            code="TELEGRAM_ALREADY_LINKED",
        )

    link = TelegramLink(user_id=user.id, telegram_id=telegram_id)
    token_row.used_at = now
    session.add(link)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "This Telegram account is already linked to a user.",
            code="TELEGRAM_ALREADY_LINKED",
        ) from exc

    session.refresh(link)
    return link, user


def get_link_status(session: Session, user: User) -> TelegramLinkStatus:
    link = session.scalar(
        select(TelegramLink).where(
            TelegramLink.user_id == user.id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if link is None:
        return TelegramLinkStatus(linked=False, telegram_id=None, linked_at=None)
    return TelegramLinkStatus(
        linked=True,
        telegram_id=link.telegram_id,
        linked_at=link.linked_at,
    )


def unlink(session: Session, user: User) -> TelegramLinkStatus:
    link = session.scalar(
        select(TelegramLink).where(
            TelegramLink.user_id == user.id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if link is not None:
        link.revoked_at = utcnow()
        session.commit()
    return get_link_status(session, user)


def resolve_telegram_user(session: Session, telegram_id: int) -> User | None:
    link = session.scalar(
        select(TelegramLink).where(
            TelegramLink.telegram_id == telegram_id,
            TelegramLink.revoked_at.is_(None),
        )
    )
    if link is None:
        return None
    return session.get(User, link.user_id)
