from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationAppError,
)
from app.core.pagination import decode_cursor, encode_cursor
from app.db.base import utcnow
from app.domain.expenses import EXPENSE_CATEGORIES
from app.domain.splits import (
    Allocation,
    ExpenseItem,
    PercentageAllocation,
    SplitResult,
    SplitValidationError,
    WeightedAllocation,
    calculate_split,
    validate_payer_allocations,
)
from app.models import (
    Expense,
    ExpensePayer,
    ExpenseShare,
    Group,
    GroupMember,
    User,
)
from app.schemas.expense import (
    AllocationRead,
    EqualSplitIn,
    ExactSplitIn,
    ExpenseCreate,
    ExpensePage,
    ExpensePreview,
    ExpenseRead,
    ExpenseUpdate,
    ItemizedSplitIn,
    PayerAllocationIn,
    PercentageSplitIn,
    PreviewExpense,
    PreviewValidation,
    SplitIn,
    WeightedSplitIn,
)
from app.services.groups import (
    ensure_not_archived,
    lock_group,
    require_active_members,
    require_membership,
)
from app.services.write_quota import consume_write_or_raise


def _domain_error(exc: SplitValidationError) -> ValidationAppError:
    return ValidationAppError(
        exc.message,
        details=[{"field": exc.field, "reason": exc.reason}],
    )


def _normalize_category(value: str) -> str:
    normalized = value.strip().lower()
    if normalized not in EXPENSE_CATEGORIES:
        raise ValidationAppError(
            "Unknown expense category.",
            details=[{"field": "category", "reason": "unknown_category"}],
        )
    return normalized


def _resolve_currency(group: Group, currency: str | None) -> str:
    value = (currency or group.currency).upper()
    if value != group.currency:
        raise ValidationAppError(
            "Expense currency must match the group currency.",
            details=[{"field": "currency", "reason": "currency_mismatch"}],
        )
    return value


def _prepare_payers(
    session: Session,
    group_id: UUID,
    amount_minor: int,
    allocations: Sequence[PayerAllocationIn],
) -> tuple[Allocation, ...]:
    try:
        validated = validate_payer_allocations(
            amount_minor,
            [
                Allocation(user_id=item.user_id, amount_minor=item.amount_minor)
                for item in allocations
            ],
        )
    except SplitValidationError as exc:
        raise _domain_error(exc) from exc

    require_active_members(
        session,
        group_id,
        [allocation.user_id for allocation in validated],
        field="payer_allocations",
    )
    return validated


def _prepare_split(
    session: Session,
    group_id: UUID,
    amount_minor: int,
    split: SplitIn,
) -> SplitResult:
    try:
        if isinstance(split, EqualSplitIn):
            result = calculate_split(
                amount_minor=amount_minor,
                method="equal",
                participant_ids=split.participant_user_ids,
            )
            field = "split.participant_user_ids"
        elif isinstance(split, ExactSplitIn):
            result = calculate_split(
                amount_minor=amount_minor,
                method="exact",
                exact_allocations=[
                    Allocation(user_id=item.user_id, amount_minor=item.amount_minor)
                    for item in split.allocations
                ],
            )
            field = "split.allocations"
        elif isinstance(split, PercentageSplitIn):
            result = calculate_split(
                amount_minor=amount_minor,
                method="percentage",
                percentage_allocations=[
                    PercentageAllocation(
                        user_id=item.user_id,
                        basis_points=item.basis_points,
                    )
                    for item in split.allocations
                ],
            )
            field = "split.allocations"
        elif isinstance(split, WeightedSplitIn):
            result = calculate_split(
                amount_minor=amount_minor,
                method="weighted",
                weighted_allocations=[
                    WeightedAllocation(user_id=item.user_id, weight=item.weight)
                    for item in split.allocations
                ],
            )
            field = "split.allocations"
        elif isinstance(split, ItemizedSplitIn):
            result = calculate_split(
                amount_minor=amount_minor,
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
            field = "split.items"
        else:  # pragma: no cover - defensive for future union members
            raise SplitValidationError(
                "Unsupported split method.",
                field="split.method",
                reason="unsupported_method",
            )
    except SplitValidationError as exc:
        raise _domain_error(exc) from exc

    require_active_members(
        session,
        group_id,
        [allocation.user_id for allocation in result.allocations],
        field=field,
    )
    return result


def _allocation_reads(allocations: Sequence[Allocation]) -> list[AllocationRead]:
    return [
        AllocationRead(user_id=allocation.user_id, amount_minor=allocation.amount_minor)
        for allocation in allocations
    ]


def _to_expense_read(expense: Expense) -> ExpenseRead:
    return ExpenseRead(
        id=expense.id,
        group_id=expense.group_id,
        description=expense.description,
        amount_minor=expense.amount_minor,
        currency=expense.currency,
        category=expense.category,
        expense_date=expense.expense_date,
        notes=expense.notes,
        split_method=expense.split_method,
        created_by=expense.created_by,
        created_at=expense.created_at,
        updated_at=expense.updated_at,
        deleted_at=expense.deleted_at,
        payer_allocations=[
            AllocationRead(user_id=payer.user_id, amount_minor=payer.amount_minor)
            for payer in expense.payers
        ],
        allocations=[
            AllocationRead(user_id=share.user_id, amount_minor=share.amount_minor)
            for share in expense.shares
        ],
    )


def preview_expense(
    session: Session,
    group_id: UUID,
    user: User,
    data: ExpenseCreate,
) -> ExpensePreview:
    group, _ = require_membership(session, group_id, user)
    currency = _resolve_currency(group, data.currency)
    payers = _prepare_payers(session, group.id, data.amount_minor, data.payer_allocations)
    split = _prepare_split(session, group.id, data.amount_minor, data.split)
    expense_date = data.expense_date or utcnow().date()

    total_shares = sum(allocation.amount_minor for allocation in split.allocations)
    return ExpensePreview(
        expense=PreviewExpense(
            description=data.description,
            amount_minor=data.amount_minor,
            currency=currency,
            category=data.category,
            expense_date=expense_date,
        ),
        payer_allocations=_allocation_reads(payers),
        allocations=_allocation_reads(split.allocations),
        validation=PreviewValidation(
            total_shares_minor=total_shares,
            remaining_minor=data.amount_minor - total_shares,
        ),
    )


def _find_idempotent(
    session: Session,
    group_id: UUID,
    user_id: UUID,
    key: str,
) -> Expense | None:
    return session.scalar(
        select(Expense).where(
            Expense.group_id == group_id,
            Expense.created_by == user_id,
            Expense.idempotency_key == key,
        )
    )


def _replay_idempotent(existing: Expense) -> tuple[ExpenseRead, bool]:
    if existing.deleted_at is not None:
        raise ConflictError(
            "This idempotency key belongs to a deleted expense.",
            code="IDEMPOTENCY_KEY_DELETED",
        )
    return _to_expense_read(existing), False


def create_expense(
    session: Session,
    group_id: UUID,
    user: User,
    data: ExpenseCreate,
    *,
    idempotency_key: str | None = None,
    commit: bool = True,
) -> tuple[ExpenseRead, bool]:
    group, _ = require_membership(session, group_id, user)
    ensure_not_archived(group)
    consume_write_or_raise(session, user, commit=commit)
    lock_group(session, group.id)
    # The archive flag and actor membership may have changed while waiting.
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, user)

    if idempotency_key is not None:
        existing = _find_idempotent(session, group.id, user.id, idempotency_key)
        if existing is not None:
            return _replay_idempotent(existing)

    currency = _resolve_currency(group, data.currency)
    payers = _prepare_payers(session, group.id, data.amount_minor, data.payer_allocations)
    split = _prepare_split(session, group.id, data.amount_minor, data.split)

    expense = Expense(
        group_id=group.id,
        description=data.description,
        amount_minor=data.amount_minor,
        currency=currency,
        category=data.category,
        expense_date=data.expense_date or utcnow().date(),
        notes=data.notes,
        split_method=split.method,
        created_by=user.id,
        idempotency_key=idempotency_key,
    )
    expense.payers = [
        ExpensePayer(user_id=allocation.user_id, amount_minor=allocation.amount_minor)
        for allocation in payers
    ]
    expense.shares = [
        ExpenseShare(user_id=allocation.user_id, amount_minor=allocation.amount_minor)
        for allocation in split.allocations
    ]
    session.add(expense)

    try:
        if commit:
            session.commit()
        else:
            session.flush()
    except IntegrityError:
        session.rollback()
        if idempotency_key is not None:
            existing = _find_idempotent(session, group.id, user.id, idempotency_key)
            if existing is not None:
                return _replay_idempotent(existing)
        raise

    session.refresh(expense)
    return _to_expense_read(expense), True


def _load_visible_expense(
    session: Session,
    expense_id: UUID,
    user: User,
) -> tuple[Expense, Group, GroupMember]:
    # One join returns the expense, group and active membership together. The
    # same query shape is used for a missing UUID, a soft-deleted row and an
    # expense in a group the caller cannot access, so those paths do not run
    # different numbers of membership queries.
    row = session.execute(
        select(Expense, Group, GroupMember)
        .join(Group, Group.id == Expense.group_id)
        .join(
            GroupMember,
            and_(
                GroupMember.group_id == Group.id,
                GroupMember.user_id == user.id,
                GroupMember.status == "active",
            ),
        )
        .where(
            Expense.id == expense_id,
            Expense.deleted_at.is_(None),
        )
    ).first()
    if row is None:
        raise NotFoundError("Expense not found.", code="EXPENSE_NOT_FOUND")
    return row[0], row[1], row[2]


def get_expense(session: Session, expense_id: UUID, user: User) -> ExpenseRead:
    expense, _, _ = _load_visible_expense(session, expense_id, user)
    return _to_expense_read(expense)


def _ensure_can_change(expense: Expense, user: User, membership: GroupMember) -> None:
    if expense.created_by != user.id and membership.role != "admin":
        raise ForbiddenError(
            "Only the creator or a group admin can change this expense.",
            code="EXPENSE_FORBIDDEN",
        )


def update_expense(
    session: Session,
    expense_id: UUID,
    user: User,
    data: ExpenseUpdate,
) -> ExpenseRead:
    expense, group, membership = _load_visible_expense(session, expense_id, user)
    _ensure_can_change(expense, user, membership)
    ensure_not_archived(group)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, user)
    session.refresh(expense)
    if expense.deleted_at is not None:
        raise NotFoundError("Expense not found.", code="EXPENSE_NOT_FOUND")

    changes = data.model_dump(exclude_unset=True)
    amount_changed = data.amount_minor is not None and data.amount_minor != expense.amount_minor
    new_amount = data.amount_minor if data.amount_minor is not None else expense.amount_minor

    if data.currency is not None:
        _resolve_currency(group, data.currency)

    if amount_changed and data.split is None:
        raise ValidationAppError(
            "Changing the amount requires a new split.",
            details=[{"field": "split", "reason": "required_when_amount_changes"}],
        )
    if amount_changed and data.payer_allocations is None:
        raise ValidationAppError(
            "Changing the amount requires new payer allocations.",
            details=[{"field": "payer_allocations", "reason": "required_when_amount_changes"}],
        )

    prepared_payers = None
    if data.payer_allocations is not None:
        prepared_payers = _prepare_payers(session, group.id, new_amount, data.payer_allocations)

    prepared_split = None
    if data.split is not None:
        prepared_split = _prepare_split(session, group.id, new_amount, data.split)

    if "description" in changes and data.description is not None:
        expense.description = data.description
    if "category" in changes and data.category is not None:
        expense.category = data.category
    if "expense_date" in changes and data.expense_date is not None:
        expense.expense_date = data.expense_date
    if "notes" in changes:
        expense.notes = data.notes
    if data.amount_minor is not None:
        expense.amount_minor = data.amount_minor
    if data.currency is not None:
        expense.currency = data.currency

    if prepared_payers is not None:
        expense.payers = [
            ExpensePayer(user_id=allocation.user_id, amount_minor=allocation.amount_minor)
            for allocation in prepared_payers
        ]
    if prepared_split is not None:
        expense.shares = [
            ExpenseShare(user_id=allocation.user_id, amount_minor=allocation.amount_minor)
            for allocation in prepared_split.allocations
        ]
        expense.split_method = prepared_split.method

    session.commit()
    session.refresh(expense)
    return _to_expense_read(expense)


def delete_expense(session: Session, expense_id: UUID, user: User) -> ExpenseRead:
    expense, group, membership = _load_visible_expense(session, expense_id, user)
    _ensure_can_change(expense, user, membership)
    ensure_not_archived(group)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, user)
    session.refresh(expense)
    if expense.deleted_at is not None:
        raise NotFoundError("Expense not found.", code="EXPENSE_NOT_FOUND")

    expense.deleted_at = utcnow()
    expense.deleted_by = user.id
    session.commit()
    session.refresh(expense)
    return _to_expense_read(expense)


def list_expenses(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    limit: int = 25,
    cursor: str | None = None,
    category: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    q: str | None = None,
    payer_id: UUID | None = None,
    participant_id: UUID | None = None,
) -> ExpensePage:
    group, _ = require_membership(session, group_id, user)

    stmt = select(Expense).where(
        Expense.group_id == group.id,
        Expense.deleted_at.is_(None),
    )

    if category is not None:
        stmt = stmt.where(Expense.category == _normalize_category(category))
    if from_date is not None:
        stmt = stmt.where(Expense.expense_date >= from_date)
    if to_date is not None:
        stmt = stmt.where(Expense.expense_date <= to_date)
    if q is not None and q.strip():
        stmt = stmt.where(Expense.description.ilike(f"%{q.strip()}%"))
    if payer_id is not None:
        stmt = stmt.where(
            Expense.id.in_(select(ExpensePayer.expense_id).where(ExpensePayer.user_id == payer_id))
        )
    if participant_id is not None:
        stmt = stmt.where(
            Expense.id.in_(
                select(ExpenseShare.expense_id).where(ExpenseShare.user_id == participant_id)
            )
        )

    if cursor is not None:
        created_at, expense_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                Expense.created_at < created_at,
                and_(
                    Expense.created_at == created_at,
                    Expense.id < expense_id,
                ),
            )
        )

    stmt = stmt.order_by(Expense.created_at.desc(), Expense.id.desc()).limit(limit + 1)
    rows = list(session.scalars(stmt).all())
    has_more = len(rows) > limit
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None

    return ExpensePage(
        items=[_to_expense_read(expense) for expense in page],
        next_cursor=next_cursor,
    )
