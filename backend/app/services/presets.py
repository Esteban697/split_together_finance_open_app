from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationAppError,
)
from app.domain.splits import (
    Allocation,
    ExpenseItem,
    PercentageAllocation,
    SplitValidationError,
    WeightedAllocation,
    calculate_split,
)
from app.models import SplitPreset, User
from app.schemas.expense import (
    EqualSplitIn,
    ExactSplitIn,
    ItemizedSplitIn,
    PercentageSplitIn,
    SplitIn,
    WeightedSplitIn,
)
from app.schemas.preset import SplitPresetCreate, SplitPresetRead
from app.services.groups import (
    ensure_not_archived,
    lock_group,
    require_active_members,
    require_membership,
)
from app.services.write_quota import consume_write_or_raise

_SPLIT_ADAPTER: TypeAdapter[SplitIn] = TypeAdapter(SplitIn)


def _participant_ids(split: SplitIn) -> list[UUID]:
    if isinstance(split, EqualSplitIn):
        return list(split.participant_user_ids)
    if isinstance(split, ExactSplitIn):
        return [item.user_id for item in split.allocations]
    if isinstance(split, PercentageSplitIn):
        return [item.user_id for item in split.allocations]
    if isinstance(split, WeightedSplitIn):
        return [item.user_id for item in split.allocations]
    return [user_id for item in split.items for user_id in item.participant_user_ids]


def _validate_config(split: SplitIn) -> None:
    """Validate a split config independently of a specific expense amount."""
    try:
        if isinstance(split, EqualSplitIn):
            calculate_split(
                amount_minor=1_000,
                method="equal",
                participant_ids=split.participant_user_ids,
            )
        elif isinstance(split, ExactSplitIn):
            total = sum(item.amount_minor for item in split.allocations)
            calculate_split(
                amount_minor=total,
                method="exact",
                exact_allocations=[
                    Allocation(user_id=item.user_id, amount_minor=item.amount_minor)
                    for item in split.allocations
                ],
            )
        elif isinstance(split, PercentageSplitIn):
            calculate_split(
                amount_minor=1_000,
                method="percentage",
                percentage_allocations=[
                    PercentageAllocation(
                        user_id=item.user_id,
                        basis_points=item.basis_points,
                    )
                    for item in split.allocations
                ],
            )
        elif isinstance(split, WeightedSplitIn):
            calculate_split(
                amount_minor=1_000,
                method="weighted",
                weighted_allocations=[
                    WeightedAllocation(user_id=item.user_id, weight=item.weight)
                    for item in split.allocations
                ],
            )
        elif isinstance(split, ItemizedSplitIn):
            total = sum(item.amount_minor for item in split.items)
            calculate_split(
                amount_minor=total,
                method="itemized",
                items=[
                    ExpenseItem(
                        description=item.description,
                        amount_minor=item.amount_minor,
                        participant_ids=tuple(item.participant_user_ids),
                    )
                    for item in split.items
                ],
            )
    except SplitValidationError as exc:
        raise ValidationAppError(
            exc.message,
            details=[{"field": exc.field, "reason": exc.reason}],
        ) from exc


def _to_read(preset: SplitPreset) -> SplitPresetRead:
    return SplitPresetRead(
        id=preset.id,
        group_id=preset.group_id,
        name=preset.name,
        split=_SPLIT_ADAPTER.validate_python(preset.config),
        created_by=preset.created_by,
        created_at=preset.created_at,
        updated_at=preset.updated_at,
    )


def create_preset(
    session: Session,
    group_id: UUID,
    user: User,
    data: SplitPresetCreate,
) -> SplitPresetRead:
    group, _ = require_membership(session, group_id, user)
    ensure_not_archived(group)
    consume_write_or_raise(session, user)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, user)

    _validate_config(data.split)
    require_active_members(
        session,
        group.id,
        _participant_ids(data.split),
        field="split",
    )

    existing = session.scalar(
        select(SplitPreset.id).where(
            SplitPreset.group_id == group.id,
            SplitPreset.name == data.name,
        )
    )
    if existing is not None:
        raise ConflictError(
            "A preset with that name already exists.",
            code="PRESET_EXISTS",
        )

    preset = SplitPreset(
        group_id=group.id,
        name=data.name,
        method=data.split.method,
        config=data.split.model_dump(mode="json"),
        visibility="group",
        created_by=user.id,
    )
    session.add(preset)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError(
            "A preset with that name already exists.",
            code="PRESET_EXISTS",
        ) from exc

    session.refresh(preset)
    return _to_read(preset)


def list_presets(
    session: Session,
    group_id: UUID,
    user: User,
) -> list[SplitPresetRead]:
    group, _ = require_membership(session, group_id, user)

    presets = session.scalars(
        select(SplitPreset)
        .where(
            SplitPreset.group_id == group.id,
            SplitPreset.visibility == "group",
        )
        .order_by(SplitPreset.name)
    ).all()
    return [_to_read(preset) for preset in presets]


def delete_preset(
    session: Session,
    group_id: UUID,
    preset_id: UUID,
    user: User,
) -> SplitPresetRead:
    group, _ = require_membership(session, group_id, user)
    ensure_not_archived(group)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    group, membership = require_membership(session, group.id, user)

    preset = session.get(SplitPreset, preset_id)
    if preset is None or preset.group_id != group.id:
        raise NotFoundError("Preset not found.", code="PRESET_NOT_FOUND")

    if preset.created_by != user.id and membership.role != "admin":
        raise ForbiddenError(
            "Only the creator or a group admin can delete this preset.",
            code="PRESET_FORBIDDEN",
        )

    result = _to_read(preset)
    session.delete(preset)
    session.commit()
    return result
