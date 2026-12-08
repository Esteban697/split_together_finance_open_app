from datetime import UTC, datetime, timedelta
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.db.base import utcnow
from app.models import (
    ExpenseDraft,
    Group,
    GroupMember,
    SplitPreset,
    User,
)
from app.schemas.agent import (
    AgentContext,
    AgentGroup,
    AgentMember,
    AgentPreset,
    AgentUser,
    DuplicateCandidate,
    ExpenseDraftCreate,
    ExpenseDraftRead,
)
from app.schemas.expense import ExpenseCreate, ExpensePreview, ExpenseRead, SplitIn
from app.services.expense_intelligence import find_duplicates
from app.services.expenses import create_expense, get_expense, preview_expense
from app.services.groups import ensure_not_archived, lock_group, require_membership
from app.services.write_quota import consume_write_or_raise

_PREVIEW_ADAPTER: TypeAdapter[ExpensePreview] = TypeAdapter(ExpensePreview)
_SPLIT_ADAPTER: TypeAdapter[SplitIn] = TypeAdapter(SplitIn)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def get_agent_context(session: Session, user: User) -> AgentContext:
    groups = session.scalars(
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(
            GroupMember.user_id == user.id,
            GroupMember.status == "active",
            Group.archived_at.is_(None),
        )
        .order_by(Group.name)
    ).all()

    agent_groups: list[AgentGroup] = []
    for group in groups:
        members = session.execute(
            select(User.id, User.display_name)
            .join(GroupMember, GroupMember.user_id == User.id)
            .where(
                GroupMember.group_id == group.id,
                GroupMember.status == "active",
            )
            .order_by(User.display_name)
        ).all()
        presets = session.scalars(
            select(SplitPreset)
            .where(
                SplitPreset.group_id == group.id,
                SplitPreset.visibility == "group",
            )
            .order_by(SplitPreset.name)
        ).all()

        agent_groups.append(
            AgentGroup(
                id=group.id,
                name=group.name,
                currency=group.currency,
                members=[
                    AgentMember(id=member_id, name=display_name)
                    for member_id, display_name in members
                ],
                presets=[
                    AgentPreset(
                        id=preset.id,
                        name=preset.name,
                        split=_SPLIT_ADAPTER.validate_python(preset.config),
                    )
                    for preset in presets
                ],
            )
        )

    return AgentContext(
        telegram_linked_user=AgentUser(
            id=user.id,
            display_name=user.display_name,
            default_currency=user.default_currency,
        ),
        groups=agent_groups,
    )


def _expire_if_needed(session: Session, draft: ExpenseDraft) -> None:
    if draft.status != "pending" or _as_utc(draft.expires_at) > utcnow():
        return
    # Conditional update: a concurrent confirm may commit first while this
    # request waits for the row lock. Only an actually pending draft expires.
    session.execute(
        update(ExpenseDraft)
        .where(
            ExpenseDraft.id == draft.id,
            ExpenseDraft.status == "pending",
        )
        .values(status="expired")
    )
    session.commit()
    session.refresh(draft)


def _duplicates(session: Session, draft: ExpenseDraft) -> list[DuplicateCandidate]:
    payload = ExpenseCreate.model_validate(draft.payload)
    return find_duplicates(
        session,
        draft.group_id,
        payload.amount_minor,
        payload.expense_date,
    )


def _is_active_member(session: Session, group_id: UUID, user_id: UUID) -> bool:
    return (
        session.scalar(
            select(GroupMember.group_id).where(
                GroupMember.group_id == group_id,
                GroupMember.user_id == user_id,
                GroupMember.status == "active",
            )
        )
        is not None
    )


def _to_read(
    session: Session,
    draft: ExpenseDraft,
    *,
    include_duplicates: bool = True,
) -> ExpenseDraftRead:
    return ExpenseDraftRead(
        id=draft.id,
        group_id=draft.group_id,
        status=draft.status,
        expires_at=draft.expires_at,
        created_at=draft.created_at,
        confirmed_expense_id=draft.confirmed_expense_id,
        preview=_PREVIEW_ADAPTER.validate_python(draft.preview),
        duplicate_candidates=_duplicates(session, draft) if include_duplicates else [],
        source=draft.source,
    )


def create_draft(
    session: Session,
    user: User,
    data: ExpenseDraftCreate,
) -> ExpenseDraftRead:
    group, _ = require_membership(session, data.group_id, user)
    ensure_not_archived(group)
    consume_write_or_raise(session, user)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, user)

    preview = preview_expense(session, group.id, user, data.expense)
    draft = ExpenseDraft(
        user_id=user.id,
        group_id=group.id,
        payload=data.expense.model_dump(mode="json"),
        preview=preview.model_dump(mode="json"),
        receipt_extraction=data.receipt_extraction,
        source=data.source,
        status="pending",
        expires_at=utcnow() + timedelta(minutes=get_settings().agent_draft_expiry_minutes),
    )
    session.add(draft)
    session.flush()
    session.refresh(draft)
    # Compute the response while the group lock is still held so a concurrent
    # removal cannot turn this into a live-hint response for a removed member.
    result = _to_read(session, draft)
    session.commit()
    return result


def get_draft(session: Session, user: User, draft_id: UUID) -> ExpenseDraftRead:
    draft = session.get(ExpenseDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise NotFoundError("Draft not found.", code="DRAFT_NOT_FOUND")
    _expire_if_needed(session, draft)
    return _to_read(
        session,
        draft,
        include_duplicates=_is_active_member(session, draft.group_id, user.id),
    )


def confirm_draft(session: Session, user: User, draft_id: UUID) -> ExpenseRead:
    draft = session.scalar(
        select(ExpenseDraft).where(ExpenseDraft.id == draft_id).with_for_update()
    )
    if draft is None or draft.user_id != user.id:
        raise NotFoundError("Draft not found.", code="DRAFT_NOT_FOUND")

    if draft.status == "confirmed":
        if draft.confirmed_expense_id is None:
            raise ConflictError(
                "Draft was already confirmed.",
                code="DRAFT_ALREADY_CONFIRMED",
            )
        return get_expense(session, draft.confirmed_expense_id, user)
    if draft.status == "cancelled":
        raise ConflictError("Draft was cancelled.", code="DRAFT_CANCELLED")
    if draft.status == "expired":
        raise ConflictError("Draft has expired.", code="DRAFT_EXPIRED")

    if _as_utc(draft.expires_at) <= utcnow():
        draft.status = "expired"
        session.commit()
        raise ConflictError("Draft has expired.", code="DRAFT_EXPIRED")

    payload = ExpenseCreate.model_validate(draft.payload)
    # Keep the draft row lock and the expense insert in one transaction so a
    # concurrent cancel cannot succeed between the insert and the status change.
    expense, _created = create_expense(
        session,
        draft.group_id,
        user,
        payload,
        idempotency_key=f"draft:{draft.id}",
        commit=False,
    )

    draft.status = "confirmed"
    draft.confirmed_expense_id = expense.id
    session.commit()
    return expense


def cancel_draft(session: Session, user: User, draft_id: UUID) -> ExpenseDraftRead:
    draft = session.scalar(
        select(ExpenseDraft).where(ExpenseDraft.id == draft_id).with_for_update()
    )
    if draft is None or draft.user_id != user.id:
        raise NotFoundError("Draft not found.", code="DRAFT_NOT_FOUND")

    if draft.status == "confirmed":
        raise ConflictError(
            "Draft was already confirmed.",
            code="DRAFT_ALREADY_CONFIRMED",
        )
    if draft.status == "cancelled":
        return _to_read(
            session,
            draft,
            include_duplicates=_is_active_member(session, draft.group_id, user.id),
        )
    if draft.status == "expired":
        raise ConflictError("Draft has expired.", code="DRAFT_EXPIRED")

    if _as_utc(draft.expires_at) <= utcnow():
        draft.status = "expired"
        session.commit()
        raise ConflictError("Draft has expired.", code="DRAFT_EXPIRED")

    draft.status = "cancelled"
    session.commit()
    session.refresh(draft)
    return _to_read(
        session,
        draft,
        include_duplicates=_is_active_member(session, draft.group_id, user.id),
    )
