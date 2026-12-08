from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.errors import ValidationAppError
from app.core.pagination import decode_cursor, encode_cursor
from app.db.base import utcnow
from app.models import Settlement, User
from app.schemas.settlement import (
    SettlementCreate,
    SettlementPage,
    SettlementRead,
)
from app.services.balances import net_balances
from app.services.groups import (
    ensure_not_archived,
    lock_group,
    require_group_members,
    require_membership,
)
from app.services.write_quota import consume_write_or_raise


def _display_names(
    session: Session,
    user_ids: Sequence[UUID],
) -> dict[UUID, str]:
    if not user_ids:
        return {}
    rows = session.execute(
        select(User.id, User.display_name).where(User.id.in_(set(user_ids)))
    ).all()
    return {user_id: display_name for user_id, display_name in rows}


def _to_read(
    settlement: Settlement,
    *,
    currency: str,
    names: dict[UUID, str],
) -> SettlementRead:
    return SettlementRead(
        id=settlement.id,
        group_id=settlement.group_id,
        from_user_id=settlement.from_user_id,
        from_display_name=names.get(settlement.from_user_id, "Member"),
        to_user_id=settlement.to_user_id,
        to_display_name=names.get(settlement.to_user_id, "Member"),
        amount_minor=settlement.amount_minor,
        currency=currency,
        settlement_date=settlement.settlement_date,
        notes=settlement.notes,
        created_by=settlement.created_by,
        created_at=settlement.created_at,
    )


def record_settlement(
    session: Session,
    group_id: UUID,
    actor: User,
    data: SettlementCreate,
) -> SettlementRead:
    group, _ = require_membership(session, group_id, actor)
    ensure_not_archived(group)
    consume_write_or_raise(session, actor)
    lock_group(session, group.id)
    session.refresh(group)
    ensure_not_archived(group)
    require_membership(session, group.id, actor)

    if data.from_user_id == data.to_user_id:
        raise ValidationAppError(
            "A settlement needs two different members.",
            details=[{"field": "to_user_id", "reason": "same_member"}],
        )
    require_group_members(session, group.id, [data.from_user_id], field="from_user_id")
    require_group_members(session, group.id, [data.to_user_id], field="to_user_id")

    net = net_balances(session, group.id)
    from_net = net.get(data.from_user_id, 0)
    to_net = net.get(data.to_user_id, 0)

    if from_net >= 0:
        raise ValidationAppError(
            "This member has no outstanding debt to settle.",
            details=[{"field": "from_user_id", "reason": "no_outstanding_debt"}],
        )
    if data.amount_minor > -from_net:
        raise ValidationAppError(
            "Settlement exceeds the member's outstanding debt.",
            details=[{"field": "amount_minor", "reason": "exceeds_outstanding"}],
        )
    if to_net <= 0:
        raise ValidationAppError(
            "This member has no outstanding credit to receive.",
            details=[{"field": "to_user_id", "reason": "no_outstanding_credit"}],
        )
    if data.amount_minor > to_net:
        raise ValidationAppError(
            "Settlement exceeds the recipient's outstanding credit.",
            details=[{"field": "amount_minor", "reason": "exceeds_recipient_credit"}],
        )

    settlement = Settlement(
        group_id=group.id,
        from_user_id=data.from_user_id,
        to_user_id=data.to_user_id,
        amount_minor=data.amount_minor,
        settlement_date=data.settlement_date or utcnow().date(),
        notes=data.notes,
        created_by=actor.id,
    )
    session.add(settlement)
    session.commit()
    session.refresh(settlement)

    names = _display_names(session, [data.from_user_id, data.to_user_id])
    return _to_read(settlement, currency=group.currency, names=names)


def list_settlements(
    session: Session,
    group_id: UUID,
    user: User,
    *,
    limit: int = 25,
    cursor: str | None = None,
) -> SettlementPage:
    group, _ = require_membership(session, group_id, user)

    from_user = aliased(User)
    to_user = aliased(User)
    stmt = (
        select(Settlement, from_user.display_name, to_user.display_name)
        .join(from_user, from_user.id == Settlement.from_user_id)
        .join(to_user, to_user.id == Settlement.to_user_id)
        .where(Settlement.group_id == group.id)
    )
    if cursor is not None:
        created_at, settlement_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                Settlement.created_at < created_at,
                and_(
                    Settlement.created_at == created_at,
                    Settlement.id < settlement_id,
                ),
            )
        )
    stmt = stmt.order_by(Settlement.created_at.desc(), Settlement.id.desc()).limit(limit + 1)

    rows = session.execute(stmt).all()
    has_more = len(rows) > limit
    page = rows[:limit]

    items = [
        _to_read(
            settlement,
            currency=group.currency,
            names={
                settlement.from_user_id: from_name,
                settlement.to_user_id: to_name,
            },
        )
        for settlement, from_name, to_name in page
    ]
    next_cursor = (
        encode_cursor(page[-1][0].created_at, page[-1][0].id) if has_more and page else None
    )
    return SettlementPage(items=items, next_cursor=next_cursor)
