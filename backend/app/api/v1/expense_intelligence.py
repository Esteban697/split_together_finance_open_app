from uuid import UUID

from fastapi import APIRouter, Request

from app.auth.dependencies import CurrentUser, DbSession
from app.core.envelope import Envelope, envelope
from app.schemas.expense_intelligence import (
    ExpenseSuggestionRequest,
    ExpenseSuggestionsRead,
)
from app.services import expense_intelligence as suggestion_service

router = APIRouter(tags=["intelligence"])


@router.post(
    "/groups/{group_id}/expenses/suggestions",
    response_model=Envelope[ExpenseSuggestionsRead],
)
def suggest_expense(
    request: Request,
    group_id: UUID,
    data: ExpenseSuggestionRequest,
    user: CurrentUser,
    session: DbSession,
) -> Envelope[ExpenseSuggestionsRead]:
    return envelope(
        request,
        suggestion_service.get_expense_suggestions(
            session,
            group_id,
            user,
            data,
        ),
    )
