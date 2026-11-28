from uuid import UUID

from sqlalchemy.orm import Session

from app.models import User
from app.schemas.me import MeUpdate


def upsert_user(
    session: Session,
    user_id: UUID,
    *,
    email: str | None,
    display_name: str | None,
) -> User:
    """Create the local profile on first sign-in and keep auth-owned fields in sync."""
    user = session.get(User, user_id)
    if user is None:
        fallback = display_name or (email.split("@")[0] if email else "Member")
        user = User(id=user_id, email=email, display_name=fallback[:100])
        session.add(user)
        session.commit()
        session.refresh(user)
        return user

    if email is not None and user.email != email:
        user.email = email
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

    session.commit()
    session.refresh(user)
    return user
