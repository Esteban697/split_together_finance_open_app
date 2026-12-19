"""Targeted invitations for existing application users."""

from typing import cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.db.base import utcnow
from app.models import Group, GroupInvitation, GroupMember, User
from app.schemas.group import MemberRead
from app.schemas.invitation import InvitationAccepted
from app.schemas.invitee import (
    GroupInvitationRead,
    GroupInvitationStatusRead,
    InvitationStatus,
    InviteCandidateRead,
    InviteeCreate,
    MyInvitationRead,
)
from app.services.groups import (
    ensure_not_archived,
    lock_group,
    lock_group_for_member,
    require_membership,
    to_group_read,
)
from app.services.write_quota import consume_write_or_raise

MAX_SEARCH_RESULTS = 10


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _email_hint(email: str | None, *, exact: bool = False) -> str | None:
    if not email:
        return None
    if exact:
        return email
    local, _, domain = email.partition("@")
    if not domain:
        return "***"
    return f"{local[:1]}***@{domain}"


def search_candidates(
    session: Session,
    group_id: UUID,
    actor: User,
    query: str,
) -> list[InviteCandidateRead]:
    group, _ = require_membership(session, group_id, actor, admin=True)
    text = query.strip()
    if len(text) < 2:
        return []

    statement = select(User).where(User.id != actor.id)
    exact_email = "@" in text
    if exact_email:
        statement = statement.where(func.lower(User.email) == text.lower())
    else:
        statement = statement.where(
            User.display_name.ilike(
                f"%{_escape_like(text)}%",
                escape="\\",
            )
        )

    statement = statement.where(
        User.id.not_in(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group.id,
                GroupMember.status == "active",
            )
        ),
        User.id.not_in(
            select(GroupInvitation.invited_user_id).where(
                GroupInvitation.group_id == group.id,
                GroupInvitation.status == "pending",
            )
        ),
    )
    users = session.scalars(
        statement.order_by(User.display_name, User.id).limit(MAX_SEARCH_RESULTS)
    ).all()
    return [
        InviteCandidateRead(
            user_id=user.id,
            display_name=user.display_name,
            avatar_color=user.avatar_color,
            email_hint=_email_hint(user.email, exact=exact_email),
        )
        for user in users
    ]


def _status(value: str) -> InvitationStatus:
    return cast(InvitationStatus, value)


def _to_read(invitation: GroupInvitation, invited: User) -> GroupInvitationRead:
    return GroupInvitationRead(
        id=invitation.id,
        group_id=invitation.group_id,
        invited_user_id=invitation.invited_user_id,
        invited_display_name=invited.display_name,
        avatar_color=invited.avatar_color,
        email_hint=_email_hint(invited.email),
        status=_status(invitation.status),
        created_at=invitation.created_at,
    )


def create_invitee(
    session: Session,
    group_id: UUID,
    actor: User,
    data: InviteeCreate,
) -> GroupInvitationRead:
    group, _ = lock_group_for_member(session, group_id, actor, admin=True)
    ensure_not_archived(group)
    consume_write_or_raise(session, actor, commit=False)

    invited = session.get(User, data.user_id)
    if invited is None:
        raise NotFoundError("User not found.", code="USER_NOT_FOUND")
    if invited.id == actor.id:
        raise ValidationAppError(
            "You cannot invite yourself.",
            details=[{"field": "user_id", "reason": "self_invite"}],
        )

    membership = session.get(GroupMember, (group.id, invited.id))
    if membership is not None and membership.status == "active":
        raise ConflictError(
            "This user is already a group member.",
            code="ALREADY_MEMBER",
        )

    pending = session.scalar(
        select(GroupInvitation.id).where(
            GroupInvitation.group_id == group.id,
            GroupInvitation.invited_user_id == invited.id,
            GroupInvitation.status == "pending",
        )
    )
    if pending is not None:
        raise ConflictError(
            "This user already has a pending invitation.",
            code="INVITATION_EXISTS",
        )

    invitation = GroupInvitation(
        group_id=group.id,
        invited_user_id=invited.id,
        invited_by=actor.id,
        status="pending",
    )
    session.add(invitation)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "This user already has a pending invitation.",
            code="INVITATION_EXISTS",
        ) from exc
    session.refresh(invitation)
    return _to_read(invitation, invited)


def list_pending_invitees(
    session: Session,
    group_id: UUID,
    actor: User,
) -> list[GroupInvitationRead]:
    group, _ = require_membership(session, group_id, actor, admin=True)
    rows = session.execute(
        select(GroupInvitation, User)
        .join(User, User.id == GroupInvitation.invited_user_id)
        .where(
            GroupInvitation.group_id == group.id,
            GroupInvitation.status == "pending",
        )
        .order_by(GroupInvitation.created_at.desc())
    ).all()
    return [_to_read(invitation, invited) for invitation, invited in rows]


def revoke_invitee(
    session: Session,
    group_id: UUID,
    invitation_id: UUID,
    actor: User,
) -> GroupInvitationStatusRead:
    group, _ = lock_group_for_member(session, group_id, actor, admin=True)
    ensure_not_archived(group)
    invitation = session.scalar(
        select(GroupInvitation)
        .where(
            GroupInvitation.id == invitation_id,
            GroupInvitation.group_id == group.id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")
    if invitation.status != "pending":
        raise ConflictError(
            "This invitation is no longer pending.",
            code="INVITATION_NOT_PENDING",
        )
    invitation.status = "revoked"
    invitation.responded_at = utcnow()
    session.commit()
    session.refresh(invitation)
    return GroupInvitationStatusRead(
        id=invitation.id,
        status=_status(invitation.status),
        responded_at=invitation.responded_at,
    )


def list_my_invitations(session: Session, user: User) -> list[MyInvitationRead]:
    rows = session.execute(
        select(GroupInvitation, Group, User.display_name)
        .join(Group, Group.id == GroupInvitation.group_id)
        .join(User, User.id == GroupInvitation.invited_by)
        .where(
            GroupInvitation.invited_user_id == user.id,
            GroupInvitation.status == "pending",
            Group.archived_at.is_(None),
        )
        .order_by(GroupInvitation.created_at.desc())
    ).all()
    return [
        MyInvitationRead(
            id=invitation.id,
            group_id=group.id,
            group_name=group.name,
            group_icon=group.icon,
            group_currency=group.currency,
            invited_by_display_name=inviter_name,
            created_at=invitation.created_at,
        )
        for invitation, group, inviter_name in rows
    ]


def _accepted_read(
    session: Session,
    group: Group,
    membership: GroupMember,
) -> InvitationAccepted:
    member = session.get(User, membership.user_id)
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
        member=MemberRead.from_member(
            user_id=membership.user_id,
            display_name=member.display_name if member else "Member",
            avatar_color=member.avatar_color if member else None,
            role=membership.role,
            status=membership.status,
            joined_at=membership.joined_at,
        ),
    )


def accept_my_invitation(
    session: Session,
    user: User,
    invitation_id: UUID,
) -> InvitationAccepted:
    invitation = session.scalar(
        select(GroupInvitation).where(
            GroupInvitation.id == invitation_id,
            GroupInvitation.invited_user_id == user.id,
        )
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")

    group = session.get(Group, invitation.group_id)
    if group is None:
        raise NotFoundError("Group not found.", code="GROUP_NOT_FOUND")

    # Group-first lock order matches create/revoke and avoids accept/revoke
    # deadlocks. Re-read the invitation under the lock.
    lock_group(session, group.id)
    session.refresh(group)
    if group.archived_at is not None:
        raise ConflictError("Group is archived.", code="GROUP_ARCHIVED")
    invitation = session.scalar(
        select(GroupInvitation)
        .where(
            GroupInvitation.id == invitation_id,
            GroupInvitation.invited_user_id == user.id,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")

    if invitation.status == "accepted":
        membership = session.get(GroupMember, (group.id, user.id))
        if membership is not None and membership.status == "active":
            return _accepted_read(session, group, membership)
        raise ConflictError(
            "This invitation was already used.",
            code="INVITATION_ALREADY_USED",
        )
    if invitation.status != "pending":
        raise ConflictError(
            "This invitation is no longer pending.",
            code="INVITATION_NOT_PENDING",
        )

    now = utcnow()
    membership = session.get(GroupMember, (group.id, user.id))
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
        # A removed admin must not regain admin rights through re-invitation.
        membership.role = "member"
        membership.status = "active"
        membership.joined_at = now
        membership.left_at = None

    invitation.status = "accepted"
    invitation.responded_at = now
    session.commit()
    session.refresh(membership)
    session.refresh(group)
    return _accepted_read(session, group, membership)


def decline_my_invitation(
    session: Session,
    user: User,
    invitation_id: UUID,
) -> GroupInvitationStatusRead:
    invitation = session.scalar(
        select(GroupInvitation)
        .where(
            GroupInvitation.id == invitation_id,
            GroupInvitation.invited_user_id == user.id,
        )
        .with_for_update()
    )
    if invitation is None:
        raise NotFoundError("Invitation not found.", code="INVITATION_NOT_FOUND")
    if invitation.status == "declined":
        return GroupInvitationStatusRead(
            id=invitation.id,
            status=_status(invitation.status),
            responded_at=invitation.responded_at,
        )
    if invitation.status != "pending":
        raise ConflictError(
            "This invitation is no longer pending.",
            code="INVITATION_NOT_PENDING",
        )
    invitation.status = "declined"
    invitation.responded_at = utcnow()
    session.commit()
    session.refresh(invitation)
    return GroupInvitationStatusRead(
        id=invitation.id,
        status=_status(invitation.status),
        responded_at=invitation.responded_at,
    )
