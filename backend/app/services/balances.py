from uuid import UUID

from sqlalchemy import and_, func, select, union_all
from sqlalchemy.orm import Session

from app.domain.balances import Balance, optimize_balances
from app.models import (
    Expense,
    ExpensePayer,
    ExpenseShare,
    GroupMember,
    Settlement,
    User,
)
from app.schemas.settlement import (
    GroupBalances,
    MemberBalance,
    SettlementSuggestion,
    SettlementSuggestions,
)
from app.services.groups import require_membership


def net_balances(session: Session, group_id: UUID) -> dict[UUID, int]:
    """Net position per user: paid minus owed plus settlements sent minus received.

    Sending a settlement reduces the sender's debt (increases their net), while
    receiving one reduces the recipient's credit. This is the economically
    correct direction; using the opposite signs would double-count debts.
    """
    paid = (
        select(
            ExpensePayer.user_id.label("user_id"),
            ExpensePayer.amount_minor.label("amount_minor"),
        )
        .join(Expense, Expense.id == ExpensePayer.expense_id)
        .where(Expense.group_id == group_id, Expense.deleted_at.is_(None))
    )
    owed = (
        select(
            ExpenseShare.user_id.label("user_id"),
            (-ExpenseShare.amount_minor).label("amount_minor"),
        )
        .join(Expense, Expense.id == ExpenseShare.expense_id)
        .where(Expense.group_id == group_id, Expense.deleted_at.is_(None))
    )
    sent = select(
        Settlement.from_user_id.label("user_id"),
        Settlement.amount_minor.label("amount_minor"),
    ).where(Settlement.group_id == group_id)
    received = select(
        Settlement.to_user_id.label("user_id"),
        (-Settlement.amount_minor).label("amount_minor"),
    ).where(Settlement.group_id == group_id)

    flows = union_all(paid, owed, sent, received).subquery()
    rows = session.execute(
        select(flows.c.user_id, func.sum(flows.c.amount_minor)).group_by(flows.c.user_id)
    ).all()
    return {user_id: int(total) for user_id, total in rows}


def _profiles(
    session: Session,
    group_id: UUID,
    user_ids: set[UUID],
) -> dict[UUID, tuple[str, str | None, str]]:
    if not user_ids:
        return {}
    rows = session.execute(
        select(
            User.id,
            User.display_name,
            User.avatar_color,
            GroupMember.status,
        )
        .outerjoin(
            GroupMember,
            and_(
                GroupMember.user_id == User.id,
                GroupMember.group_id == group_id,
            ),
        )
        .where(User.id.in_(user_ids))
    ).all()
    return {
        user_id: (display_name, avatar_color, status or "removed")
        for user_id, display_name, avatar_color, status in rows
    }


def get_balances(session: Session, group_id: UUID, user: User) -> GroupBalances:
    group, _ = require_membership(session, group_id, user)
    net = net_balances(session, group.id)

    active_ids = set(
        session.scalars(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group.id,
                GroupMember.status == "active",
            )
        ).all()
    )
    relevant = active_ids | {user_id for user_id, amount in net.items() if amount != 0}
    profiles = _profiles(session, group.id, relevant)

    members = [
        MemberBalance(
            user_id=user_id,
            display_name=profiles.get(user_id, ("Member", None, "removed"))[0],
            avatar_color=profiles.get(user_id, ("Member", None, "removed"))[1],
            status=profiles.get(user_id, ("Member", None, "removed"))[2],
            net_minor=net.get(user_id, 0),
        )
        for user_id in relevant
    ]
    members.sort(key=lambda member: (member.display_name.lower(), str(member.user_id)))

    return GroupBalances(
        group_id=group.id,
        currency=group.currency,
        members=members,
        total_minor=sum(net.values()),
    )


def get_suggestions(
    session: Session,
    group_id: UUID,
    user: User,
) -> SettlementSuggestions:
    balances = get_balances(session, group_id, user)
    names = {member.user_id: member.display_name for member in balances.members}

    transfers = optimize_balances(
        [
            Balance(user_id=member.user_id, amount_minor=member.net_minor)
            for member in balances.members
        ]
    )
    suggestions = [
        SettlementSuggestion(
            from_user_id=transfer.from_user_id,
            from_display_name=names[transfer.from_user_id],
            to_user_id=transfer.to_user_id,
            to_display_name=names[transfer.to_user_id],
            amount_minor=transfer.amount_minor,
        )
        for transfer in transfers.transfers
    ]

    return SettlementSuggestions(
        group_id=balances.group_id,
        currency=balances.currency,
        suggestions=suggestions,
        total_minor=sum(item.amount_minor for item in suggestions),
        strategy=transfers.strategy,
        greedy_transfer_count=transfers.greedy_transfer_count,
    )
