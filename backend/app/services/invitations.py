import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.db.base import utcnow
from app.models import Group, GroupMember, Invitation, User
from app.schemas.group import MemberRead
from app.schemas.invitation import InvitationAccepted, InvitationCreate
from app.services.groups import (
    ensure_not_archived,
    lock_group,
    require_membership,
    to_group_read,
)
from app.services.write_quota import consume_write_or_raise


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def create_invitation(
    session: Session,
    group_id: UUID,
    actor: User,
    data: InvitationCreate,
) -> tuple[Invitation, str]:
    group, _ = require_membership(session, group_id, actor, admin=True)
    ensure_not_archived(group)
    consume_write_or_raise(session, actor)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, actor, admin=True)

    settings = get_settings()
    days = data.expires_in_days or settings.invitation_expiry_days
    if days > settings.invitation_max_expiry_days:
        raise ValidationAppError(
            f"Invitations can last at most {settings.invitation_max_expiry_days} days.",
            details=[{"field": "expires_in_days", "reason": "above_maximum"}],
        )

    token = secrets.token_urlsafe(32)
    invitation = Invitation(
        group_id=group.id,
        token_hash=_hash_token(token),
        created_by=actor.id,
        expires_at=utcnow() + timedelta(days=days),
    )
    session.add(invitation)
    session.commit()
    session.refresh(invitation)
    return invitation, token


def accept_invitation(session: Session, user: User, token: str) -> InvitationAccepted:
    token_hash = _hash_token(token)
    invitation = session.scalar(select(Invitation).where(Invitation.token_hash == token_hash))
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")

    group = session.get(Group, invitation.group_id)
    if group is None:
        raise NotFoundError("Group not found.", code="GROUP_NOT_FOUND")
    # Group-first lock order matches revoke_invitation and the other group
    # mutations; the invitation row is re-read under the lock below.
    lock_group(session, group.id)
    session.refresh(group)
    invitation = session.scalar(
        select(Invitation)
        .where(Invitation.token_hash == token_hash)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")
    if group.archived_at is not None:
        raise ConflictError("Group is archived.", code="GROUP_ARCHIVED")

    now = utcnow()
    if invitation.revoked_at is not None:
        raise ConflictError("Invitation was revoked.", code="INVITATION_REVOKED")
    if invitation.accepted_at is not None:
        raise ConflictError("Invitation was already used.", code="INVITATION_ALREADY_USED")
    if _as_utc(invitation.expires_at) <= now:
        raise ConflictError("Invitation has expired.", code="INVITATION_EXPIRED")

    membership = session.get(GroupMember, (group.id, user.id))
    if membership is not None and membership.status == "active":
        raise ConflictError(
            "You are already a member of this group.",
            code="ALREADY_MEMBER",
        )

    if membership is None:
        membership = GroupMember(
            group_id=group.id,
            user_id=user.id,
            role="member",
            status="active",
            joined_at=now,
        )
        session.add(membership)
    else:
        # A removed admin must not regain admin rights through a new invite.
        membership.role = "member"
        membership.status = "active"
        membership.joined_at = now
        membership.left_at = None

    invitation.accepted_by = user.id
    invitation.accepted_at = now

    session.commit()
    session.refresh(membership)
    session.refresh(group)

    member = MemberRead.from_member(
        user_id=user.id,
        display_name=user.display_name,
        avatar_color=user.avatar_color,
        role=membership.role,
        status=membership.status,
        joined_at=membership.joined_at,
    )
    member_count = session.scalar(
        select(func.count())
        .select_from(GroupMember)
        .where(
            GroupMember.group_id == group.id,
            GroupMember.status == "active",
        )
    )

    return InvitationAccepted(
        group=to_group_read(group, membership.role, member_count or 0),
        member=member,
    )


def revoke_invitation(
    session: Session,
    group_id: UUID,
    invitation_id: UUID,
    actor: User,
) -> Invitation:
    group, _ = require_membership(session, group_id, actor, admin=True)
    ensure_not_archived(group)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, actor, admin=True)

    invitation = session.get(Invitation, invitation_id)
    if invitation is None or invitation.group_id != group.id:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")

    if invitation.accepted_at is not None:
        raise ConflictError(
            "Invitation was already used.",
            code="INVITATION_ALREADY_USED",
        )

    if invitation.revoked_at is None:
        invitation.revoked_at = utcnow()
        session.commit()
        session.refresh(invitation)

    return invitation
