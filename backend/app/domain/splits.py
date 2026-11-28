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
    """Validate multi-payer allocations: positive amounts that total the expense."""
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


def calculate_split(
    *,
    amount_minor: int,
    method: str,
    participant_ids: Sequence[UUID] = (),
    exact_allocations: Sequence[Allocation] = (),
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

    raise SplitValidationError(
        "Unsupported split method.",
        field="split.method",
        reason="unsupported_method",
    )
