from uuid import UUID, uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.domain.balances import Balance, TransferSuggestion, simplify_balances


def test_two_member_balance_simplifies_to_one_transfer() -> None:
    creditor, debtor = uuid4(), uuid4()

    result = simplify_balances([Balance(creditor, 1000), Balance(debtor, -1000)])

    assert result == (TransferSuggestion(debtor, creditor, 1000),)


def test_multiple_creditors_are_paid_in_deterministic_order() -> None:
    first, second, debtor = UUID(int=1), UUID(int=2), UUID(int=3)

    result = simplify_balances(
        [
            Balance(first, 500),
            Balance(second, 500),
            Balance(debtor, -1000),
        ]
    )

    assert result == (
        TransferSuggestion(debtor, first, 500),
        TransferSuggestion(debtor, second, 500),
    )


def test_simplification_is_independent_of_input_order() -> None:
    first, second, third = uuid4(), uuid4(), uuid4()
    balances = [
        Balance(first, 700),
        Balance(second, -300),
        Balance(third, -400),
    ]

    assert simplify_balances(balances) == simplify_balances(list(reversed(balances)))


def test_simplification_rejects_unbalanced_input() -> None:
    with pytest.raises(ValueError, match="sum to zero"):
        simplify_balances([Balance(uuid4(), 100)])


def test_empty_balances_produce_no_transfers() -> None:
    assert simplify_balances([]) == ()


@given(data=st.data())
def test_simplification_always_reconciles(data) -> None:
    count = data.draw(st.integers(min_value=1, max_value=8))
    user_ids = data.draw(st.lists(st.uuids(), min_size=count, max_size=count, unique=True))
    amounts = data.draw(
        st.lists(
            st.integers(min_value=-(10**6), max_value=10**6),
            min_size=count - 1,
            max_size=count - 1,
        )
    )
    amounts.append(-sum(amounts))

    balances = [
        Balance(user_id=user_id, amount_minor=amount)
        for user_id, amount in zip(user_ids, amounts, strict=True)
    ]
    suggestions = simplify_balances(balances)

    remaining = {balance.user_id: balance.amount_minor for balance in balances}
    for suggestion in suggestions:
        assert suggestion.amount_minor > 0
        remaining[suggestion.from_user_id] += suggestion.amount_minor
        remaining[suggestion.to_user_id] -= suggestion.amount_minor

    assert all(amount == 0 for amount in remaining.values())
    assert sum(item.amount_minor for item in suggestions) == sum(
        balance.amount_minor for balance in balances if balance.amount_minor > 0
    )
    nonzero = sum(1 for balance in balances if balance.amount_minor != 0)
    assert len(suggestions) <= max(nonzero - 1, 0)
