from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationAppError,
)
from app.db.base import utcnow
from app.models import Expense, Group, GroupMember, User
from app.schemas.group import GroupCreate, GroupRead, GroupUpdate, MemberRead
from app.services.write_quota import consume_write_or_raise


def _member_counts(session: Session, group_ids: Sequence[UUID]) -> dict[UUID, int]:
    if not group_ids:
        return {}
    rows = session.execute(
        select(GroupMember.group_id, func.count())
        .where(
            GroupMember.group_id.in_(group_ids),
            GroupMember.status == "active",
        )
        .group_by(GroupMember.group_id)
    ).all()
    return {group_id: count for group_id, count in rows}


def to_group_read(group: Group, role: str, member_count: int) -> GroupRead:
    return GroupRead(
        id=group.id,
        name=group.name,
        description=group.description,
        currency=group.currency,
        icon=group.icon,
        budget_minor=group.budget_minor,
        start_date=group.start_date,
        end_date=group.end_date,
        created_by=group.created_by,
        created_at=group.created_at,
        archived_at=group.archived_at,
        my_role=role,
        member_count=member_count,
    )


def list_groups(
    session: Session,
    user: User,
    *,
    include_archived: bool = False,
) -> list[GroupRead]:
    stmt = (
        select(Group, GroupMember.role)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == user.id, GroupMember.status == "active")
        .order_by(Group.created_at.desc())
    )
    if not include_archived:
        stmt = stmt.where(Group.archived_at.is_(None))

    rows = session.execute(stmt).all()
    counts = _member_counts(session, [group.id for group, _ in rows])
    return [to_group_read(group, role, counts.get(group.id, 0)) for group, role in rows]


def create_group(session: Session, owner: User, data: GroupCreate) -> GroupRead:
    consume_write_or_raise(session, owner)
    group = Group(
        name=data.name,
        description=data.description,
        currency=data.currency,
        icon=data.icon,
        budget_minor=data.budget_minor,
        start_date=data.start_date,
        end_date=data.end_date,
        created_by=owner.id,
    )
    session.add(group)
    session.flush()

    session.add(
        GroupMember(
            group_id=group.id,
            user_id=owner.id,
            role="admin",
            status="active",
            joined_at=utcnow(),
        )
    )
    session.commit()
    session.refresh(group)
    return to_group_read(group, "admin", 1)


def require_membership(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    admin: bool = False,
) -> tuple[Group, GroupMember]:
    """Load a group for an active member, hiding non-member resources as 404."""
    group = session.get(Group, group_id)
    if group is None:
        raise NotFoundError("Group not found.", code="GROUP_NOT_FOUND")

    membership = session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == user.id,
            GroupMember.status == "active",
        )
    )
    if membership is None:
        raise NotFoundError("Group not found.", code="GROUP_NOT_FOUND")
    if admin and membership.role != "admin":
        raise ForbiddenError("Only group admins can do that.", code="ADMIN_REQUIRED")
    return group, membership


def ensure_not_archived(group: Group) -> None:
    if group.archived_at is not None:
        raise ConflictError("Group is archived and read-only.", code="GROUP_ARCHIVED")


def lock_group(session: Session, group_id: UUID) -> None:
    """Serialize balance-affecting writes for one group.

    Settlement validation reads the current net balances before inserting a
    record. Locking the group row closes the check-then-act window between two
    concurrent settlements or expense writes.
    """
    session.execute(select(Group.id).where(Group.id == group_id).with_for_update())


def lock_group_for_member(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    admin: bool = False,
) -> tuple[Group, GroupMember]:
    """Lock a group row and re-check the actor's current membership and role."""
    group, _ = require_membership(session, group_id, user, admin=admin)
    lock_group(session, group.id)
    session.refresh(group)
    return require_membership(session, group_id, user, admin=admin)


def require_active_members(
    session: Session,
    group_id: UUID,
    user_ids: Sequence[UUID],
    *,
    field: str,
) -> None:
    """Reject any referenced user who is not an active member of the group."""
    wanted = set(user_ids)
    if not wanted:
        return

    active = set(
        session.scalars(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group_id,
                GroupMember.user_id.in_(wanted),
                GroupMember.status == "active",
            )
        ).all()
    )
    missing = sorted(wanted - active)
    if missing:
        raise ValidationAppError(
            "Every payer and participant must be an active group member.",
            details=[
                {"field": field, "reason": "not_a_member", "user_id": str(user_id)}
                for user_id in missing
            ],
        )


def require_group_members(
    session: Session,
    group_id: UUID,
    user_ids: Sequence[UUID],
    *,
    field: str,
) -> None:
    """Require a historical membership row (active or removed), not an invite."""
    wanted = set(user_ids)
    if not wanted:
        return

    existing = set(
        session.scalars(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group_id,
                GroupMember.user_id.in_(wanted),
                GroupMember.status.in_(("active", "removed")),
            )
        ).all()
    )
    missing = sorted(wanted - existing)
    if missing:
        raise ValidationAppError(
            "User is not a member of this group.",
            details=[
                {"field": field, "reason": "not_a_member", "user_id": str(user_id)}
                for user_id in missing
            ],
        )


def get_group_detail(session: Session, group_id: UUID, user: User) -> GroupRead:
    group, membership = require_membership(session, group_id, user)
    counts = _member_counts(session, [group.id])
    return to_group_read(group, membership.role, counts.get(group.id, 0))


def update_group(
    session: Session,
    group_id: UUID,
    user: User,
    data: GroupUpdate,
) -> GroupRead:
    group, membership = lock_group_for_member(session, group_id, user, admin=True)
    ensure_not_archived(group)

    changes = data.model_dump(exclude_unset=True)

    name = changes.get("name")
    name_changed = isinstance(name, str) and name != group.name
    if isinstance(name, str):
        group.name = name

    currency = changes.get("currency")
    if isinstance(currency, str) and currency != group.currency:
        has_expenses = session.scalar(
            select(Expense.id).where(Expense.group_id == group.id).limit(1)
        )
        if has_expenses is not None:
            raise ConflictError(
                "Group currency cannot change once expenses exist.",
                code="GROUP_CURRENCY_LOCKED",
            )
        group.currency = currency

    description_changed = "description" in changes and changes["description"] != group.description
    if "description" in changes:
        group.description = changes["description"]
    if "icon" in changes:
        group.icon = changes["icon"]
    elif name_changed or description_changed:
        # Let the client request a fresh AI icon for the new context.
        group.icon = None
    if "budget_minor" in changes:
        group.budget_minor = changes["budget_minor"]

    new_start = changes.get("start_date", group.start_date)
    new_end = changes.get("end_date", group.end_date)
    if new_start is not None and new_end is not None and new_start > new_end:
        raise ValidationAppError(
            "End date must be on or after start date.",
            details=[{"field": "end_date", "reason": "before_start_date"}],
        )
    if "start_date" in changes:
        group.start_date = changes["start_date"]
    if "end_date" in changes:
        group.end_date = changes["end_date"]

    session.commit()
    session.refresh(group)
    counts = _member_counts(session, [group.id])
    return to_group_read(group, membership.role, counts.get(group.id, 0))


def archive_group(session: Session, group_id: UUID, user: User) -> GroupRead:
    group, membership = lock_group_for_member(session, group_id, user, admin=True)
    if group.archived_at is None:
        group.archived_at = utcnow()
        session.commit()
        session.refresh(group)

    counts = _member_counts(session, [group.id])
    return to_group_read(group, membership.role, counts.get(group.id, 0))


def list_members(session: Session, group_id: UUID, user: User) -> list[MemberRead]:
    group, _ = require_membership(session, group_id, user)

    rows = session.execute(
        select(GroupMember, User)
        .join(User, User.id == GroupMember.user_id)
        .where(
            GroupMember.group_id == group.id,
            GroupMember.status.in_(("active", "invited")),
        )
        .order_by(User.display_name)
    ).all()

    return [
        MemberRead.from_member(
            user_id=membership.user_id,
            display_name=member.display_name,
            avatar_color=member.avatar_color,
            role=membership.role,
            status=membership.status,
            joined_at=membership.joined_at,
        )
        for membership, member in rows
    ]


def remove_member(
    session: Session,
    group_id: UUID,
    actor: User,
    target_user_id: UUID,
) -> MemberRead:
    group, _ = lock_group_for_member(session, group_id, actor, admin=True)
    ensure_not_archived(group)

    target = session.get(GroupMember, (group.id, target_user_id))
    if target is None or target.status != "active":
        raise NotFoundError("Member not found.", code="MEMBER_NOT_FOUND")

    if target.role == "admin":
        admin_count = session.scalar(
            select(func.count())
            .select_from(GroupMember)
            .where(
                GroupMember.group_id == group.id,
                GroupMember.status == "active",
                GroupMember.role == "admin",
            )
        )
        if (admin_count or 0) <= 1:
            raise ConflictError(
                "Cannot remove the last admin of a group.",
                code="LAST_ADMIN",
            )

    target.status = "removed"
    target.left_at = utcnow()
    session.commit()
    session.refresh(target)

    member = session.get(User, target_user_id)
    return MemberRead.from_member(
        user_id=target.user_id,
        display_name=member.display_name if member else "Member",
        avatar_color=member.avatar_color if member else None,
        role=target.role,
        status=target.status,
        joined_at=target.joined_at,
    )
