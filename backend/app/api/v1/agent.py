from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.auth.agent import AgentIdentity, get_agent_identity
from app.auth.dependencies import DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.agent import (
    AgentContext,
    ExpenseDraftCreate,
    ExpenseDraftRead,
)
from app.schemas.expense import ExpenseRead
from app.services import agent as agent_service

AgentUser = Annotated[AgentIdentity, Depends(get_agent_identity)]

router = APIRouter(tags=["agent"])


@router.get("/agent/context", response_model=Envelope[AgentContext])
def get_context(
    request: Request,
    identity: AgentUser,
    session: DbSession,
) -> Envelope[AgentContext]:
    return envelope(
        request,
        agent_service.get_agent_context(session, identity.user),
    )


@router.post(
    "/agent/expense-drafts",
    response_model=Envelope[ExpenseDraftRead],
    status_code=201,
)
def create_expense_draft(
    request: Request,
    data: ExpenseDraftCreate,
    identity: AgentUser,
    session: DbSession,
) -> Envelope[ExpenseDraftRead]:
    draft = agent_service.create_draft(session, identity.user, data)
    return envelope(request, draft)


@router.get(
    "/agent/expense-drafts/{draft_id}",
    response_model=Envelope[ExpenseDraftRead],
)
def get_expense_draft(
    request: Request,
    draft_id: UUID,
    identity: AgentUser,
    session: DbSession,
) -> Envelope[ExpenseDraftRead]:
    draft = agent_service.get_draft(session, identity.user, draft_id)
    return envelope(request, draft)


@router.post(
    "/agent/expense-drafts/{draft_id}/confirm",
    response_model=Envelope[ExpenseRead],
)
def confirm_expense_draft(
    request: Request,
    draft_id: UUID,
    identity: AgentUser,
    session: DbSession,
) -> Envelope[ExpenseRead]:
    expense = agent_service.confirm_draft(session, identity.user, draft_id)
    return envelope(request, expense)


@router.post(
    "/agent/expense-drafts/{draft_id}/cancel",
    response_model=Envelope[ExpenseDraftRead],
)
def cancel_expense_draft(
    request: Request,
    draft_id: UUID,
    identity: AgentUser,
    session: DbSession,
) -> Envelope[ExpenseDraftRead]:
    draft = agent_service.cancel_draft(session, identity.user, draft_id)
    return envelope(request, draft)
