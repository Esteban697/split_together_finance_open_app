"""Deterministic, framework-independent debt simplification.

Balances use the group convention: a positive amount means the group owes
the user (a credit); a negative amount means the user owes the group (a debt).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Balance:
    user_id: UUID
    amount_minor: int


@dataclass(frozen=True, slots=True)
class TransferSuggestion:
    from_user_id: UUID
    to_user_id: UUID
    amount_minor: int


@dataclass(slots=True)
class _OpenBalance:
    user_id: UUID
    amount_minor: int


def simplify_balances(balances: Sequence[Balance]) -> tuple[TransferSuggestion, ...]:
    """Greedily pair debtors with creditors, most-owed and largest-credit first.

    Ties are broken by user id, making the output deterministic regardless of
    input order. The result is advisory only and never moves money.
    """
    total = sum(balance.amount_minor for balance in balances)
    if total != 0:
        raise ValueError("Balances must sum to zero.")

    debtors = [
        _OpenBalance(balance.user_id, -balance.amount_minor)
        for balance in balances
        if balance.amount_minor < 0
    ]
    creditors = [
        _OpenBalance(balance.user_id, balance.amount_minor)
        for balance in balances
        if balance.amount_minor > 0
    ]
    debtors.sort(key=lambda item: (-item.amount_minor, item.user_id))
    creditors.sort(key=lambda item: (-item.amount_minor, item.user_id))

    suggestions: list[TransferSuggestion] = []
    debtor_index = 0
    creditor_index = 0

    while debtor_index < len(debtors) and creditor_index < len(creditors):
        debtor = debtors[debtor_index]
        creditor = creditors[creditor_index]
        amount = min(debtor.amount_minor, creditor.amount_minor)

        suggestions.append(
            TransferSuggestion(
                from_user_id=debtor.user_id,
                to_user_id=creditor.user_id,
                amount_minor=amount,
            )
        )
        debtor.amount_minor -= amount
        creditor.amount_minor -= amount

        if debtor.amount_minor == 0:
            debtor_index += 1
        if creditor.amount_minor == 0:
            creditor_index += 1

    return tuple(suggestions)
