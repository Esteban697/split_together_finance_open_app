from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.splits import (
    Allocation,
    SplitValidationError,
    calculate_split,
    split_equal,
    split_exact,
    validate_payer_allocations,
)


def test_equal_split_distributes_remainder_deterministically() -> None:
    participants = [uuid4(), uuid4(), uuid4()]

    result = split_equal(10_001, participants)

    assert sum(item.amount_minor for item in result) == 10_001
    assert sorted(item.amount_minor for item in result) == [3333, 3334, 3334]
    assert [item.user_id for item in result] == sorted(participants)


def test_equal_split_is_order_independent() -> None:
    participants = [uuid4(), uuid4(), uuid4()]

    assert split_equal(100, participants) == split_equal(100, list(reversed(participants)))


def test_equal_split_single_participant() -> None:
    user_id = uuid4()

    assert split_equal(999, [user_id]) == (Allocation(user_id, 999),)


def test_equal_split_rejects_duplicate_participants() -> None:
    user_id = uuid4()

    with pytest.raises(SplitValidationError) as excinfo:
        split_equal(100, [user_id, user_id])

    assert excinfo.value.reason == "duplicate_participant"


@pytest.mark.parametrize("amount", [0, -1])
def test_equal_split_rejects_non_positive_amount(amount: int) -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        split_equal(amount, [uuid4()])

    assert excinfo.value.reason == "must_be_positive"


def test_equal_split_rejects_empty_participants() -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        split_equal(100, [])

    assert excinfo.value.reason == "empty"


def test_exact_split_reconciles_and_sorts() -> None:
    first, second, third = uuid4(), uuid4(), uuid4()
    allocations = [
        Allocation(first, 5000),
        Allocation(second, 4000),
        Allocation(third, 3640),
    ]

    result = split_exact(12_640, allocations)

    assert sum(item.amount_minor for item in result) == 12_640
    assert [item.user_id for item in result] == sorted([first, second, third])


def test_exact_split_allows_zero_share() -> None:
    allocations = [Allocation(uuid4(), 1000), Allocation(uuid4(), 0)]

    result = split_exact(1000, allocations)

    assert sorted(item.amount_minor for item in result) == [0, 1000]


def test_exact_split_rejects_sum_mismatch() -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        split_exact(1000, [Allocation(uuid4(), 999)])

    assert excinfo.value.reason == "sum_mismatch"


def test_exact_split_rejects_negative_amounts() -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        split_exact(1000, [Allocation(uuid4(), 1100), Allocation(uuid4(), -100)])

    assert excinfo.value.reason == "negative_amount"


def test_payer_allocations_must_total_the_amount() -> None:
    user_id = uuid4()

    with pytest.raises(SplitValidationError) as excinfo:
        validate_payer_allocations(1000, [Allocation(user_id, 900)])

    assert excinfo.value.reason == "sum_mismatch"


def test_payer_allocations_must_be_positive() -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        validate_payer_allocations(1000, [Allocation(uuid4(), 0)])

    assert excinfo.value.reason == "must_be_positive"


def test_payer_allocations_support_multiple_payers() -> None:
    first, second = uuid4(), uuid4()

    result = validate_payer_allocations(
        1000,
        [Allocation(first, 600), Allocation(second, 400)],
    )

    assert sum(item.amount_minor for item in result) == 1000


def test_calculate_split_describes_rounding_strategy() -> None:
    result = calculate_split(
        amount_minor=100,
        method="equal",
        participant_ids=[uuid4(), uuid4(), uuid4()],
    )

    assert result.method == "equal"
    assert result.rounding_strategy == "remainder_to_lowest_user_ids"
    assert sum(item.amount_minor for item in result.allocations) == 100


def test_calculate_split_rejects_unknown_method() -> None:
    with pytest.raises(SplitValidationError) as excinfo:
        calculate_split(amount_minor=100, method="magic")

    assert excinfo.value.reason == "unsupported_method"


@given(
    amount=st.integers(min_value=1, max_value=10**12),
    participant_ids=st.lists(st.uuids(), min_size=1, max_size=20, unique=True),
)
def test_equal_allocations_always_reconcile(
    amount: int,
    participant_ids: list[UUID],
) -> None:
    allocations = split_equal(amount, participant_ids)

    assert sum(item.amount_minor for item in allocations) == amount
    assert {item.user_id for item in allocations} == set(participant_ids)
    assert all(item.amount_minor >= 0 for item in allocations)


@given(data=st.data())
def test_exact_allocations_always_reconcile_for_valid_input(data) -> None:
    count = data.draw(st.integers(min_value=1, max_value=10))
    user_ids = data.draw(st.lists(st.uuids(), min_size=count, max_size=count, unique=True))
    amounts = data.draw(
        st.lists(
            st.integers(min_value=0, max_value=10**9),
            min_size=count,
            max_size=count,
        )
    )
    if sum(amounts) == 0:
        amounts[0] = 1

    total = sum(amounts)
    allocations = [
        Allocation(user_id=user_id, amount_minor=amount)
        for user_id, amount in zip(user_ids, amounts, strict=True)
    ]

    result = split_exact(total, allocations)

    assert sum(item.amount_minor for item in result) == total
    assert [item.user_id for item in result] == sorted(user_ids)
