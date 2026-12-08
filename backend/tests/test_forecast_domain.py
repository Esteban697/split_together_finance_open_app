from datetime import date

import pytest

from app.domain.forecast import calculate_forecast


def test_no_budget_has_no_forecast() -> None:
    assert (
        calculate_forecast(
            budget_minor=None,
            spent_minor=1000,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 10),
            today=date(2026, 12, 5),
        )
        is None
    )


def test_budget_without_dates_reports_budget_progress() -> None:
    result = calculate_forecast(
        budget_minor=10_000,
        spent_minor=4_000,
        start_date=None,
        end_date=None,
        today=date(2026, 12, 5),
    )

    assert result is not None
    assert result.status == "budget_only"
    assert result.percent_used == 40
    assert result.remaining_minor == 6_000
    assert result.projected_total_minor is None


def test_forecast_projects_on_track() -> None:
    result = calculate_forecast(
        budget_minor=10_000,
        spent_minor=5_000,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 10),
        today=date(2026, 12, 5),
    )

    assert result is not None
    assert result.status == "on_track"
    assert result.elapsed_days == 5
    assert result.total_days == 10
    assert result.average_daily_minor == 1_000
    assert result.projected_total_minor == 10_000
    assert result.projected_over_under_minor == 0


def test_forecast_projects_over_budget() -> None:
    result = calculate_forecast(
        budget_minor=10_000,
        spent_minor=6_000,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 10),
        today=date(2026, 12, 5),
    )

    assert result is not None
    assert result.status == "over_budget"
    assert result.projected_total_minor == 12_000
    assert result.projected_over_under_minor == 2_000


def test_forecast_handles_not_started_and_insufficient_data() -> None:
    not_started = calculate_forecast(
        budget_minor=10_000,
        spent_minor=0,
        start_date=date(2026, 12, 8),
        end_date=date(2026, 12, 12),
        today=date(2026, 12, 5),
    )
    insufficient = calculate_forecast(
        budget_minor=10_000,
        spent_minor=0,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 10),
        today=date(2026, 12, 5),
    )

    assert not_started is not None
    assert not_started.status == "not_started"
    assert not_started.elapsed_days == 0
    assert insufficient is not None
    assert insufficient.status == "insufficient_data"
    assert insufficient.projected_total_minor is None


def test_completed_forecast_uses_actual_spend() -> None:
    result = calculate_forecast(
        budget_minor=10_000,
        spent_minor=9_000,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 5),
        today=date(2026, 12, 6),
    )

    assert result is not None
    assert result.status == "completed"
    assert result.projected_total_minor == 9_000
    assert result.projected_over_under_minor == -1_000


def test_invalid_date_order_is_rejected() -> None:
    with pytest.raises(ValueError, match="on or after"):
        calculate_forecast(
            budget_minor=10_000,
            spent_minor=0,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 1),
            today=date(2026, 12, 5),
        )
