from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.agent import (
    MAX_DRAFT_METADATA_BYTES,
    ExpenseDraftCreate,
)
from app.schemas.expense import MAX_SPLIT_PARTICIPANTS, EqualSplitIn


def test_equal_split_rejects_oversized_participant_list() -> None:
    with pytest.raises(ValidationError):
        EqualSplitIn(
            method="equal",
            participant_user_ids=[uuid4() for _ in range(MAX_SPLIT_PARTICIPANTS + 1)],
        )


def test_expense_draft_rejects_oversized_metadata() -> None:
    with pytest.raises(ValidationError, match="too large"):
        ExpenseDraftCreate(
            group_id=uuid4(),
            expense={
                "description": "Dinner",
                "amount_minor": 1000,
                "payer_allocations": [{"user_id": str(uuid4()), "amount_minor": 1000}],
                "split": {"method": "equal", "participant_user_ids": [str(uuid4())]},
            },
            source={"blob": "x" * (MAX_DRAFT_METADATA_BYTES + 1)},
        )


def test_expense_draft_rejects_deeply_nested_metadata() -> None:
    nested: dict[str, object] = {"leaf": True}
    for _ in range(1000):
        nested = {"nested": nested}

    with pytest.raises(ValidationError, match="nested too deeply"):
        ExpenseDraftCreate(
            group_id=uuid4(),
            expense={
                "description": "Dinner",
                "amount_minor": 1000,
                "payer_allocations": [{"user_id": str(uuid4()), "amount_minor": 1000}],
                "split": {"method": "equal", "participant_user_ids": [str(uuid4())]},
            },
            source=nested,
        )
