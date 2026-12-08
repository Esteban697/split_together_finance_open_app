from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

AlertType = Literal[
    "over_budget",
    "budget_period_ending",
    "inactive_open_balance",
    "new_activity",
]
AlertSeverity = Literal["info", "warning"]


class AlertRead(BaseModel):
    id: str
    type: AlertType
    severity: AlertSeverity
    group_id: UUID
    group_name: str
    currency: str
    params: dict[str, str | int] = Field(default_factory=dict)
