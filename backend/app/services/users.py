from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.avatar import default_avatar_color
from app.models import User
from app.schemas.me import MeUpdate


def _fallback_display_name(email: str | None, display_name: str | None) -> str:
    fallback = display_name or (email.split("@")[0] if email else "Member")
    return fallback[:100]


def upsert_user(
    session: Session,
    user_id: UUID,
    *,
    email: str | None,
    display_name: str | None,
) -> User:
    """Create the local profile on first dev sign-in and keep email in sync."""
    user = session.get(User, user_id)
    if user is None:
        user = User(
            id=user_id,
            email=email,
            display_name=_fallback_display_name(email, display_name),
            avatar_color=default_avatar_color(_fallback_display_name(email, display_name)),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    changed = False
    if user.avatar_color is None:
        user.avatar_color = default_avatar_color(user.display_name)
        changed = True
    if email is not None and user.email != email:
        user.email = email
        changed = True
    if changed:
        session.commit()
    return user


def upsert_firebase_user(
    session: Session,
    firebase_uid: str,
    *,
    email: str | None,
    display_name: str | None,
) -> User:
    """Map a Firebase UID to a stable UUID application user profile."""
    user = session.scalar(select(User).where(User.firebase_uid == firebase_uid))
    if user is None:
        user_id = uuid4()
        user = User(
            id=user_id,
            firebase_uid=firebase_uid,
            email=email,
            display_name=_fallback_display_name(email, display_name),
            avatar_color=default_avatar_color(_fallback_display_name(email, display_name)),
        )
        session.add(user)
        try:
            session.commit()
        except IntegrityError:
            # Another first request created the profile concurrently.
            session.rollback()
            user = session.scalar(select(User).where(User.firebase_uid == firebase_uid))
            if user is None:
                raise
        else:
            session.refresh(user)
            return user

    changed = False
    if user.avatar_color is None:
        user.avatar_color = default_avatar_color(user.display_name)
        changed = True
    if email is not None and user.email != email:
        user.email = email
        changed = True
    if changed:
        session.commit()
    return user


def update_me(session: Session, user: User, data: MeUpdate) -> User:
    changes = data.model_dump(exclude_unset=True)

    display_name = changes.get("display_name")
    if isinstance(display_name, str):
        user.display_name = display_name

    default_currency = changes.get("default_currency")
    if isinstance(default_currency, str):
        user.default_currency = default_currency

    if "avatar_color" in changes:
        user.avatar_color = changes["avatar_color"]

    session.commit()
    session.refresh(user)
    return user
