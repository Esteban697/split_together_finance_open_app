"""A mock of the external Telegram assistant, using only public HTTP endpoints."""

from typing import Any

from fastapi.testclient import TestClient

from tests.support import agent_headers


class ExternalAssistant:
    """Stand-in for the separate assistant project consuming the public API."""

    def __init__(
        self,
        client: TestClient,
        *,
        user_headers: dict[str, str] | None,
        telegram_id: int,
    ) -> None:
        self.client = client
        self.user_headers = user_headers
        self.telegram_id = telegram_id

    @property
    def headers(self) -> dict[str, str]:
        return agent_headers(self.telegram_id)

    def link_account(self) -> None:
        if self.user_headers is None:
            raise RuntimeError("A user token is required to start linking.")
        start = self.client.post(
            "/api/v1/integrations/telegram/link/start",
            headers=self.user_headers,
        )
        assert start.status_code == 201, start.text
        token = start.json()["data"]["token"]

        complete = self.client.post(
            "/api/v1/integrations/telegram/link/complete",
            json={"token": token},
            headers=self.headers,
        )
        assert complete.status_code == 200, complete.text

    def context(self) -> tuple[int, dict[str, Any]]:
        response = self.client.get("/api/v1/agent/context", headers=self.headers)
        return response.status_code, response.json()

    def create_draft(self, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        response = self.client.post(
            "/api/v1/agent/expense-drafts",
            json=body,
            headers=self.headers,
        )
        return response.status_code, response.json()

    def get_draft(self, draft_id: str) -> tuple[int, dict[str, Any]]:
        response = self.client.get(
            f"/api/v1/agent/expense-drafts/{draft_id}",
            headers=self.headers,
        )
        return response.status_code, response.json()

    def confirm(self, draft_id: str) -> tuple[int, dict[str, Any]]:
        response = self.client.post(
            f"/api/v1/agent/expense-drafts/{draft_id}/confirm",
            headers=self.headers,
        )
        return response.status_code, response.json()

    def cancel(self, draft_id: str) -> tuple[int, dict[str, Any]]:
        response = self.client.post(
            f"/api/v1/agent/expense-drafts/{draft_id}/cancel",
            headers=self.headers,
        )
        return response.status_code, response.json()
