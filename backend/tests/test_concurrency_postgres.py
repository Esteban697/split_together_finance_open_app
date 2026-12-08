"""Concurrency invariants that require real PostgreSQL row locking.

SQLite ignores SELECT ... FOR UPDATE, so these tests are skipped unless
TEST_POSTGRES_URL points at a disposable database whose name contains "test".
"""

import os
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import ConflictError, ValidationAppError
from app.db.base import Base, utcnow
from app.models import Expense, ExpenseDraft, Group, GroupMember, Settlement, User
from app.schemas.agent import ExpenseDraftCreate
from app.schemas.expense import EqualSplitIn, ExpenseCreate, PayerAllocationIn
from app.schemas.group import GroupCreate, GroupUpdate
from app.schemas.settlement import SettlementCreate
from app.services.agent import cancel_draft, confirm_draft, create_draft
from app.services.expenses import create_expense
from app.services.groups import create_group, update_group
from app.services.settlements import record_settlement

TEST_POSTGRES_URL = os.environ.get("TEST_POSTGRES_URL")

pytestmark = pytest.mark.skipif(
    not TEST_POSTGRES_URL,
    reason="TEST_POSTGRES_URL is required for PostgreSQL concurrency tests",
)


@pytest.fixture(scope="module")
def pg_factory() -> sessionmaker[Session]:
    assert TEST_POSTGRES_URL is not None
    database = make_url(TEST_POSTGRES_URL).database or ""
    if "test" not in database.lower():
        pytest.skip("TEST_POSTGRES_URL must point at a test database")

    engine = create_engine(TEST_POSTGRES_URL, pool_size=5, max_overflow=5)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory: sessionmaker[Session] = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


def _user(factory: sessionmaker[Session], name: str) -> User:
    with factory() as session:
        user = User(id=uuid4(), display_name=name)
        session.add(user)
        session.commit()
        return user


def _add_member(
    session: Session,
    group_id: Any,
    user_id: Any,
) -> None:
    session.add(
        GroupMember(
            group_id=group_id,
            user_id=user_id,
            role="member",
            status="active",
            joined_at=utcnow(),
        )
    )
    session.commit()


def _expense_payload(
    *,
    payer: User,
    participants: list[User],
    amount_minor: int = 1000,
    currency: str = "EUR",
) -> ExpenseCreate:
    return ExpenseCreate(
        description="Dinner",
        amount_minor=amount_minor,
        currency=currency,
        category="food_drink",
        expense_date=date.today(),
        payer_allocations=[PayerAllocationIn(user_id=payer.id, amount_minor=amount_minor)],
        split=EqualSplitIn(
            method="equal",
            participant_user_ids=[participant.id for participant in participants],
        ),
    )


def _run_pair(
    factory: sessionmaker[Session],
    left: Callable[[Session], Any],
    right: Callable[[Session], Any],
) -> dict[str, tuple[str, Any]]:
    barrier = threading.Barrier(2)
    results: dict[str, tuple[str, Any]] = {}

    def run(name: str, operation: Callable[[Session], Any]) -> None:
        with factory() as session:
            barrier.wait(timeout=10)
            try:
                results[name] = ("ok", operation(session))
            except Exception as exc:
                session.rollback()
                results[name] = ("error", exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(run, "left", left),
            pool.submit(run, "right", right),
        ]
        for future in futures:
            future.result(timeout=20)
    return results


def test_concurrent_settlements_cannot_overpay(
    pg_factory: sessionmaker[Session],
) -> None:
    alice = _user(pg_factory, "Alex")
    bob = _user(pg_factory, "Bob")
    with pg_factory() as session:
        group = create_group(
            session,
            alice,
            GroupCreate(name="Settlement race", currency="EUR"),
        )
        _add_member(session, group.id, bob.id)
        create_expense(
            session,
            group.id,
            alice,
            _expense_payload(payer=alice, participants=[alice, bob]),
        )
    group_id = group.id

    def settle(session: Session) -> Any:
        actor = session.get(User, alice.id)
        return record_settlement(
            session,
            group_id,
            actor,
            SettlementCreate(
                from_user_id=bob.id,
                to_user_id=alice.id,
                amount_minor=500,
            ),
        )

    results = _run_pair(pg_factory, settle, settle)

    assert sorted(result[0] for result in results.values()) == ["error", "ok"]
    assert any(
        isinstance(result[1], ValidationAppError)
        for result in results.values()
        if result[0] == "error"
    )
    with pg_factory() as session:
        count = session.scalar(
            select(func.count()).select_from(Settlement).where(Settlement.group_id == group_id)
        )
    assert count == 1


def test_concurrent_confirm_and_cancel_are_exclusive(
    pg_factory: sessionmaker[Session],
) -> None:
    alice = _user(pg_factory, "Alex")
    with pg_factory() as session:
        group = create_group(
            session,
            alice,
            GroupCreate(name="Draft race", currency="EUR"),
        )
        draft = create_draft(
            session,
            alice,
            ExpenseDraftCreate(
                group_id=group.id,
                expense=_expense_payload(payer=alice, participants=[alice]),
            ),
        )
    draft_id = draft.id

    def confirm(session: Session) -> Any:
        return confirm_draft(session, session.get(User, alice.id), draft_id)

    def cancel(session: Session) -> Any:
        return cancel_draft(session, session.get(User, alice.id), draft_id)

    results = _run_pair(pg_factory, confirm, cancel)

    assert sorted(result[0] for result in results.values()) == ["error", "ok"]
    assert any(
        isinstance(result[1], ConflictError) for result in results.values() if result[0] == "error"
    )
    with pg_factory() as session:
        stored = session.get(ExpenseDraft, draft_id)
        assert stored is not None
        expense = session.scalar(
            select(Expense).where(Expense.idempotency_key == f"draft:{draft_id}")
        )
        if stored.status == "confirmed":
            assert expense is not None
            assert stored.confirmed_expense_id == expense.id
        else:
            assert stored.status == "cancelled"
            assert expense is None


def test_concurrent_currency_change_and_expense_do_not_diverge(
    pg_factory: sessionmaker[Session],
) -> None:
    alice = _user(pg_factory, "Alex")
    with pg_factory() as session:
        group = create_group(
            session,
            alice,
            GroupCreate(name="Currency race", currency="EUR"),
        )
    group_id = group.id

    def change_currency(session: Session) -> Any:
        return update_group(
            session,
            group_id,
            session.get(User, alice.id),
            GroupUpdate(currency="USD"),
        )

    def add_expense(session: Session) -> Any:
        return create_expense(
            session,
            group_id,
            session.get(User, alice.id),
            _expense_payload(payer=alice, participants=[alice], currency="EUR"),
        )

    results = _run_pair(pg_factory, change_currency, add_expense)

    assert sorted(result[0] for result in results.values()) == ["error", "ok"]
    with pg_factory() as session:
        stored_group = session.get(Group, group_id)
        assert stored_group is not None
        expenses = session.scalars(
            select(Expense).where(
                Expense.group_id == group_id,
                Expense.deleted_at.is_(None),
            )
        ).all()
        assert all(expense.currency == stored_group.currency for expense in expenses)
        if stored_group.currency == "USD":
            assert expenses == []
