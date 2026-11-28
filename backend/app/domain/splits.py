"""Framework-independent, deterministic splitting of integer money.

All amounts are integer minor units. The functions here never touch the
database or the HTTP layer; services validate membership and persist the
returned snapshot.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Allocation:
    user_id: UUID
    amount_minor: int


@dataclass(frozen=True, slots=True)
class PercentageAllocation:
    user_id: UUID
    basis_points: int


@dataclass(frozen=True, slots=True)
class WeightedAllocation:
    user_id: UUID
    weight: int


@dataclass(frozen=True, slots=True)
class ExpenseItem:
    description: str
    amount_minor: int
    participant_ids: tuple[UUID, ...]


class SplitValidationError(ValueError):
    """Raised when split input cannot produce a reconciling allocation."""

    def __init__(self, message: str, *, field: str, reason: str) -> None:
        super().__init__(message)
        self.message = message
        self.field = field
        self.reason = reason


@dataclass(frozen=True, slots=True)
class SplitResult:
    allocations: tuple[Allocation, ...]
    method: str
    rounding_strategy: str


def _ensure_positive_amount(amount_minor: int) -> None:
    if amount_minor <= 0:
        raise SplitValidationError(
            "Expense amount must be greater than zero.",
            field="amount_minor",
            reason="must_be_positive",
        )


def _ensure_unique(user_ids: Sequence[UUID], *, field: str) -> None:
    if len(set(user_ids)) != len(user_ids):
        raise SplitValidationError(
            "Each participant may appear only once.",
            field=field,
            reason="duplicate_participant",
        )


def split_equal(amount_minor: int, participant_ids: Sequence[UUID]) -> tuple[Allocation, ...]:
    """Split equally, giving remainder minor units to the lowest UUIDs.

    Sorting by user id makes the result independent of request order:
    ``base, remainder = divmod(amount, count)``; the first ``remainder``
    participants in ascending UUID order receive one extra minor unit. The
    allocations therefore always sum exactly to ``amount_minor``.
    """
    _ensure_positive_amount(amount_minor)
    if not participant_ids:
        raise SplitValidationError(
            "At least one participant is required.",
            field="split.participant_user_ids",
            reason="empty",
        )
    _ensure_unique(participant_ids, field="split.participant_user_ids")

    participants = sorted(participant_ids)
    base, remainder = divmod(amount_minor, len(participants))
    return tuple(
        Allocation(
            user_id=user_id,
            amount_minor=base + (1 if index < remainder else 0),
        )
        for index, user_id in enumerate(participants)
    )


def split_exact(
    amount_minor: int,
    allocations: Sequence[Allocation],
) -> tuple[Allocation, ...]:
    """Validate user-supplied exact amounts and return them in stable order."""
    _ensure_positive_amount(amount_minor)
    if not allocations:
        raise SplitValidationError(
            "Exact split requires at least one allocation.",
            field="split.allocations",
            reason="empty",
        )
    _ensure_unique(
        [allocation.user_id for allocation in allocations],
        field="split.allocations",
    )
    if any(allocation.amount_minor < 0 for allocation in allocations):
        raise SplitValidationError(
            "Allocations cannot be negative.",
            field="split.allocations",
            reason="negative_amount",
        )

    total = sum(allocation.amount_minor for allocation in allocations)
    if total != amount_minor:
        raise SplitValidationError(
            "Shares must total the expense amount.",
            field="split.allocations",
            reason="sum_mismatch",
        )

    return tuple(sorted(allocations, key=lambda allocation: allocation.user_id))


def validate_payer_allocations(
    amount_minor: int,
    allocations: Sequence[Allocation],
) -> tuple[Allocation, ...]:
    """Validate payer allocations: positive amounts totaling the expense."""
    _ensure_positive_amount(amount_minor)
    if not allocations:
        raise SplitValidationError(
            "At least one payer allocation is required.",
            field="payer_allocations",
            reason="empty",
        )
    _ensure_unique(
        [allocation.user_id for allocation in allocations],
        field="payer_allocations",
    )
    if any(allocation.amount_minor <= 0 for allocation in allocations):
        raise SplitValidationError(
            "Payer amounts must be greater than zero.",
            field="payer_allocations",
            reason="must_be_positive",
        )

    total = sum(allocation.amount_minor for allocation in allocations)
    if total != amount_minor:
        raise SplitValidationError(
            "Payer allocations must total the expense amount.",
            field="payer_allocations",
            reason="sum_mismatch",
        )

    return tuple(sorted(allocations, key=lambda allocation: allocation.user_id))


def _allocate_proportionally(
    amount_minor: int,
    weighted: Sequence[tuple[UUID, int]],
    denominator: int,
) -> tuple[Allocation, ...]:
    """Largest-remainder allocation: floor each share, then give leftovers
    to the largest fractional remainders (ties: lowest user id)."""
    floors: dict[UUID, int] = {}
    remainders: list[tuple[UUID, int]] = []

    for user_id, weight in weighted:
        numerator = amount_minor * weight
        floors[user_id] = numerator // denominator
        remainders.append((user_id, numerator % denominator))

    leftover = amount_minor - sum(floors.values())
    ranked = sorted(remainders, key=lambda item: (-item[1], item[0]))
    for user_id, _ in ranked[:leftover]:
        floors[user_id] += 1

    return tuple(Allocation(user_id, floors[user_id]) for user_id in sorted(floors))


def split_percentage(
    amount_minor: int,
    allocations: Sequence[PercentageAllocation],
) -> tuple[Allocation, ...]:
    """Split by basis points (10000 = 100%), using largest-remainder rounding."""
    _ensure_positive_amount(amount_minor)
    if not allocations:
        raise SplitValidationError(
            "Percentage split requires at least one allocation.",
            field="split.allocations",
            reason="empty",
        )
    _ensure_unique(
        [allocation.user_id for allocation in allocations],
        field="split.allocations",
    )
    if any(
        allocation.basis_points < 0 or allocation.basis_points > 10_000
        for allocation in allocations
    ):
        raise SplitValidationError(
            "Basis points must be between 0 and 10000.",
            field="split.allocations",
            reason="invalid_basis_points",
        )
    total = sum(allocation.basis_points for allocation in allocations)
    if total != 10_000:
        raise SplitValidationError(
            "Percentages must total 100%.",
            field="split.allocations",
            reason="sum_mismatch",
        )

    return _allocate_proportionally(
        amount_minor,
        [(allocation.user_id, allocation.basis_points) for allocation in allocations],
        denominator=10_000,
    )


def split_weighted(
    amount_minor: int,
    allocations: Sequence[WeightedAllocation],
) -> tuple[Allocation, ...]:
    """Split by positive weights, using largest-remainder rounding."""
    _ensure_positive_amount(amount_minor)
    if not allocations:
        raise SplitValidationError(
            "Weighted split requires at least one allocation.",
            field="split.allocations",
            reason="empty",
        )
    _ensure_unique(
        [allocation.user_id for allocation in allocations],
        field="split.allocations",
    )
    if any(allocation.weight <= 0 for allocation in allocations):
        raise SplitValidationError(
            "Weights must be greater than zero.",
            field="split.allocations",
            reason="must_be_positive",
        )

    return _allocate_proportionally(
        amount_minor,
        [(allocation.user_id, allocation.weight) for allocation in allocations],
        denominator=sum(allocation.weight for allocation in allocations),
    )


def split_itemized(
    amount_minor: int,
    items: Sequence[ExpenseItem],
) -> tuple[Allocation, ...]:
    """Split each item equally among its assignees, then total per user."""
    _ensure_positive_amount(amount_minor)
    if not items:
        raise SplitValidationError(
            "Itemized split requires at least one item.",
            field="split.items",
            reason="empty",
        )
    if any(item.amount_minor <= 0 for item in items):
        raise SplitValidationError(
            "Item amounts must be greater than zero.",
            field="split.items",
            reason="must_be_positive",
        )

    item_total = sum(item.amount_minor for item in items)
    if item_total != amount_minor:
        raise SplitValidationError(
            "Items must total the expense amount.",
            field="split.items",
            reason="sum_mismatch",
        )

    totals: dict[UUID, int] = {}
    for item in items:
        if not item.participant_ids:
            raise SplitValidationError(
                "Every item needs at least one participant.",
                field="split.items",
                reason="empty_item_participants",
            )
        try:
            shares = split_equal(item.amount_minor, item.participant_ids)
        except SplitValidationError as exc:
            raise SplitValidationError(
                exc.message,
                field="split.items",
                reason=exc.reason,
            ) from exc
        for share in shares:
            totals[share.user_id] = totals.get(share.user_id, 0) + share.amount_minor

    return tuple(Allocation(user_id, totals[user_id]) for user_id in sorted(totals))


def calculate_split(
    *,
    amount_minor: int,
    method: str,
    participant_ids: Sequence[UUID] = (),
    exact_allocations: Sequence[Allocation] = (),
    percentage_allocations: Sequence[PercentageAllocation] = (),
    weighted_allocations: Sequence[WeightedAllocation] = (),
    items: Sequence[ExpenseItem] = (),
) -> SplitResult:
    """Dispatch to a split method and describe the rounding strategy used."""
    if method == "equal":
        return SplitResult(
            allocations=split_equal(amount_minor, participant_ids),
            method="equal",
            rounding_strategy="remainder_to_lowest_user_ids",
        )
    if method == "exact":
        return SplitResult(
            allocations=split_exact(amount_minor, exact_allocations),
            method="exact",
            rounding_strategy="none",
        )
    if method == "percentage":
        return SplitResult(
            allocations=split_percentage(amount_minor, percentage_allocations),
            method="percentage",
            rounding_strategy="largest_remainder_to_lowest_user_ids",
        )
    if method == "weighted":
        return SplitResult(
            allocations=split_weighted(amount_minor, weighted_allocations),
            method="weighted",
            rounding_strategy="largest_remainder_to_lowest_user_ids",
        )
    if method == "itemized":
        return SplitResult(
            allocations=split_itemized(amount_minor, items),
            method="itemized",
            rounding_strategy="per_item_equal_remainder_to_lowest_user_ids",
        )

    raise SplitValidationError(
        "Unsupported split method.",
        field="split.method",
        reason="unsupported_method",
    )
