from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request, Response

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.core.errors import ValidationAppError
from app.schemas.expense import (
    ExpenseCreate,
    ExpensePage,
    ExpensePreview,
    ExpenseRead,
    ExpenseUpdate,
)
from app.services import expenses as expense_service

router = APIRouter(tags=["expenses"])


def _parse_idempotency_key(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    try:
        return str(UUID(value.strip()))
    except ValueError as exc:
        raise ValidationAppError(
            "Idempotency-Key must be a UUID.",
            details=[{"field": "Idempotency-Key", "reason": "invalid_uuid"}],
        ) from exc


@router.get("/groups/{group_id}/expenses", response_model=Envelope[ExpensePage])
def list_expenses(
    request: Request,
    group_id: UUID,
    user: CurrentUser,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: str | None = None,
    category: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    q: str | None = None,
    payer_id: UUID | None = None,
    participant_id: UUID | None = None,
) -> Envelope[ExpensePage]:
    page = expense_service.list_expenses(
        session,
        group_id,
        user,
        limit=limit,
        cursor=cursor,
        category=category,
        from_date=from_date,
        to_date=to_date,
        q=q,
        payer_id=payer_id,
        participant_id=participant_id,
    )
    return envelope(request, page)


@router.post(
    "/groups/{group_id}/expenses/preview",
    response_model=Envelope[ExpensePreview],
)
def preview_expense(
    request: Request,
    group_id: UUID,
    data: ExpenseCreate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[ExpensePreview]:
    preview = expense_service.preview_expense(session, group_id, user, data)
    return envelope(request, preview)


@router.post(
    "/groups/{group_id}/expenses",
    response_model=Envelope[ExpenseRead],
    status_code=201,
)
def create_expense(
    request: Request,
    response: Response,
    group_id: UUID,
    data: ExpenseCreate,
    user: CurrentUser,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Envelope[ExpenseRead]:
    key = _parse_idempotency_key(idempotency_key)
    expense, created = expense_service.create_expense(
        session,
        group_id,
        user,
        data,
        idempotency_key=key,
    )
    response.status_code = 201 if created else 200
    return envelope(request, expense)


@router.get("/expenses/{expense_id}", response_model=Envelope[ExpenseRead])
def get_expense(
    request: Request,
    expense_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[ExpenseRead]:
    return envelope(request, expense_service.get_expense(session, expense_id, user))


@router.patch("/expenses/{expense_id}", response_model=Envelope[ExpenseRead])
def update_expense(
    request: Request,
    expense_id: UUID,
    data: ExpenseUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[ExpenseRead]:
    expense = expense_service.update_expense(session, expense_id, user, data)
    return envelope(request, expense)


@router.delete("/expenses/{expense_id}", response_model=Envelope[ExpenseRead])
def delete_expense(
    request: Request,
    expense_id: UUID,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[ExpenseRead]:
    expense = expense_service.delete_expense(session, expense_id, user)
    return envelope(request, expense)
