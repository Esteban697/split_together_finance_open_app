"""Deterministic in-app alerts derived from existing group data.

No delivery channel, event store or notification service is involved. Alerts are
computed on read and stay advisory.
"""

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.domain.forecast import calculate_forecast
from app.models import Expense, Group, GroupMember, Settlement, User
from app.schemas.alerts import AlertRead
from app.services.balances import net_balances

ACTIVE_BALANCE_QUIET_DAYS = 30
BUDGET_ENDING_DAYS = 3


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _group_alerts(
    session: Session,
    group: Group,
    *,
    today: date,
    since: datetime | None,
) -> list[AlertRead]:
    alerts: list[AlertRead] = []
    currency = group.currency
    group_name = group.name

    total_spend = session.scalar(
        select(func.coalesce(func.sum(Expense.amount_minor), 0)).where(
            Expense.group_id == group.id,
            Expense.deleted_at.is_(None),
        )
    )
    spent_minor = int(total_spend or 0)
    balances = net_balances(session, group.id)
    settled = all(amount == 0 for amount in balances.values())

    forecast = calculate_forecast(
        budget_minor=group.budget_minor,
        spent_minor=spent_minor,
        start_date=group.start_date,
        end_date=group.end_date,
        today=today,
    )
    if forecast is not None:
        over_minor = max(
            0,
            -forecast.remaining_minor
            if forecast.remaining_minor < 0
            else (forecast.projected_over_under_minor or 0),
        )
        if forecast.status == "over_budget" or forecast.remaining_minor < 0:
            projected = forecast.remaining_minor >= 0
            alerts.append(
                AlertRead(
                    id=f"{group.id}:over_budget",
                    type="over_budget",
                    severity="warning",
                    group_id=group.id,
                    group_name=group_name,
                    currency=currency,
                    params={
                        "budget_minor": forecast.budget_minor,
                        "spent_minor": forecast.spent_minor,
                        "over_minor": over_minor,
                        "projected": "true" if projected else "false",
                    },
                )
            )
        if group.end_date is not None:
            days_left = (group.end_date - today).days
            if 0 <= days_left <= BUDGET_ENDING_DAYS:
                alerts.append(
                    AlertRead(
                        id=f"{group.id}:budget_period_ending",
                        type="budget_period_ending",
                        severity="info",
                        group_id=group.id,
                        group_name=group_name,
                        currency=currency,
                        params={"days": days_left, "end_date": group.end_date.isoformat()},
                    )
                )

    last_activity = session.scalar(
        select(func.max(Expense.expense_date)).where(
            Expense.group_id == group.id,
            Expense.deleted_at.is_(None),
        )
    )
    last_settlement = session.scalar(
        select(func.max(Settlement.settlement_date)).where(Settlement.group_id == group.id)
    )
    activity_dates = [value for value in (last_activity, last_settlement) if value]
    latest_activity = max(activity_dates) if activity_dates else None
    if not settled and latest_activity is not None:
        inactive_days = (today - latest_activity).days
        if inactive_days > ACTIVE_BALANCE_QUIET_DAYS:
            alerts.append(
                AlertRead(
                    id=f"{group.id}:inactive_open_balance",
                    type="inactive_open_balance",
                    severity="warning",
                    group_id=group.id,
                    group_name=group_name,
                    currency=currency,
                    params={"days": inactive_days},
                )
            )

    if since is not None:
        since_utc = _as_utc(since)
        expense_updates = (
            session.scalar(
                select(func.count(Expense.id)).where(
                    Expense.group_id == group.id,
                    Expense.deleted_at.is_(None),
                    Expense.created_at > since_utc,
                )
            )
            or 0
        )
        settlement_updates = (
            session.scalar(
                select(func.count(Settlement.id)).where(
                    Settlement.group_id == group.id,
                    Settlement.created_at > since_utc,
                )
            )
            or 0
        )
        updates = int(expense_updates) + int(settlement_updates)
        if updates > 0:
            alerts.append(
                AlertRead(
                    id=f"{group.id}:new_activity",
                    type="new_activity",
                    severity="info",
                    group_id=group.id,
                    group_name=group_name,
                    currency=currency,
                    params={"count": updates},
                )
            )

    return alerts


def get_alerts(
    session: Session,
    user: User,
    *,
    since: datetime | None = None,
    today: date | None = None,
) -> list[AlertRead]:
    current_date = today or utcnow().date()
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

    alerts = [
        alert
        for group in groups
        for alert in _group_alerts(
            session,
            group,
            today=current_date,
            since=since,
        )
    ]
    priority = {
        "over_budget": 0,
        "budget_period_ending": 1,
        "inactive_open_balance": 2,
        "new_activity": 3,
    }
    alerts.sort(key=lambda alert: (priority[alert.type], alert.group_name.lower()))
    return alerts
