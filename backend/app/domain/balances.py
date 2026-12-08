"""Deterministic, framework-independent debt simplification.

Balances use the group convention: a positive amount means the group owes
the user (a credit); a negative amount means the user owes the group (a debt).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from typing import Literal
from uuid import UUID

MAX_EXACT_PARTICIPANTS = 10


@dataclass(frozen=True, slots=True)
class Balance:
    user_id: UUID
    amount_minor: int


@dataclass(frozen=True, slots=True)
class TransferSuggestion:
    from_user_id: UUID
    to_user_id: UUID
    amount_minor: int


@dataclass(frozen=True, slots=True)
class SettlementPlan:
    transfers: tuple[TransferSuggestion, ...]
    strategy: Literal["optimized", "greedy"]
    greedy_transfer_count: int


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


def optimize_balances(balances: Sequence[Balance]) -> SettlementPlan:
    """Return a minimum-transfer plan for small groups, with a greedy fallback.

    A set of nonzero balances can be partitioned into zero-sum groups. A group
    of size k settles in k - 1 transfers, so minimizing the transaction count is
    equivalent to maximizing the number of zero-sum groups. Exact search is
    limited to ten participants; larger groups keep the existing deterministic
    greedy plan.
    """
    greedy = simplify_balances(balances)
    nonzero = [balance for balance in balances if balance.amount_minor != 0]
    if not nonzero:
        return SettlementPlan((), "optimized", 0)
    if len(nonzero) > MAX_EXACT_PARTICIPANTS:
        return SettlementPlan(greedy, "greedy", len(greedy))

    ordered = sorted(nonzero, key=lambda balance: str(balance.user_id))
    amounts = [balance.amount_minor for balance in ordered]
    size = len(ordered)
    sums = [0] * (1 << size)
    for mask in range(1, 1 << size):
        bit = mask & -mask
        index = bit.bit_length() - 1
        sums[mask] = sums[mask ^ bit] + amounts[index]

    @cache
    def best_groups(mask: int) -> tuple[tuple[int, ...], ...]:
        if mask == 0:
            return ()
        first = mask & -mask
        best: tuple[tuple[int, ...], ...] = ()
        best_score = -1
        submask = mask
        while submask:
            if submask & first and sums[submask] == 0:
                rest = best_groups(mask ^ submask)
                group = tuple(index for index in range(size) if submask & (1 << index))
                candidate = tuple(sorted((group, *rest)))
                score = len(candidate)
                if score > best_score or (score == best_score and candidate < best):
                    best = candidate
                    best_score = score
            submask = (submask - 1) & mask
        return best

    groups = best_groups((1 << size) - 1)
    transfers = tuple(
        transfer
        for group in groups
        for transfer in simplify_balances([ordered[index] for index in group])
    )
    if len(transfers) > len(greedy):
        return SettlementPlan(greedy, "greedy", len(greedy))
    return SettlementPlan(transfers, "optimized", len(greedy))
