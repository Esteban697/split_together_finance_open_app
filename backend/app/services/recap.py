"""Group recap: a deterministic, shareable summary of the group's facts."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models import Expense, User
from app.schemas.recap import (
    GroupRecapRead,
    RecapCategory,
    RecapContributor,
)
from app.services.intelligence import get_group_intelligence


def get_group_recap(
    session: Session,
    group_id: UUID,
    user: User,
) -> GroupRecapRead:
    intelligence = get_group_intelligence(session, group_id, user)
    group_id = intelligence.group_id

    period_start, period_end = session.execute(
        select(
            func.min(Expense.expense_date),
            func.max(Expense.expense_date),
        ).where(
            Expense.group_id == group_id,
            Expense.deleted_at.is_(None),
        )
    ).one()

    category_insight = next(
        (insight for insight in intelligence.insights if insight.kind == "category_mix"),
        None,
    )
    contributor_insight = next(
        (insight for insight in intelligence.insights if insight.kind == "top_contributor"),
        None,
    )

    top_category = None
    if category_insight is not None:
        category = category_insight.params.get("category")
        percent = category_insight.params.get("percent")
        if isinstance(category, str) and isinstance(percent, int):
            top_category = RecapCategory(category=category, percent=percent)

    top_contributor = None
    if contributor_insight is not None:
        display_name = contributor_insight.params.get("display_name")
        amount_minor = contributor_insight.params.get("amount_minor")
        if isinstance(display_name, str) and isinstance(amount_minor, int):
            top_contributor = RecapContributor(
                display_name=display_name,
                amount_minor=amount_minor,
            )

    return GroupRecapRead(
        group_id=group_id,
        currency=intelligence.currency,
        generated_at=utcnow(),
        archived=intelligence.pulse.state == "archived",
        expense_count=intelligence.pulse.expense_count,
        total_spend_minor=intelligence.pulse.total_spend_minor,
        period_start=period_start,
        period_end=period_end,
        top_category=top_category,
        top_contributor=top_contributor,
        settled=intelligence.pulse.settled,
    )
