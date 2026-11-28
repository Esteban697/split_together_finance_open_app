"""The committed OpenAPI document is the handoff contract for the assistant."""

import json
from pathlib import Path

from app.main import app

SPEC_PATH = Path(__file__).resolve().parents[3] / "docs" / "openapi.json"

EXPECTED_AGENT_METHODS: dict[str, set[str]] = {
    "/api/v1/agent/context": {"get"},
    "/api/v1/agent/expense-drafts": {"post"},
    "/api/v1/agent/expense-drafts/{draft_id}": {"get"},
    "/api/v1/agent/expense-drafts/{draft_id}/confirm": {"post"},
    "/api/v1/agent/expense-drafts/{draft_id}/cancel": {"post"},
    "/api/v1/integrations/telegram/link/start": {"post"},
    "/api/v1/integrations/telegram/link/complete": {"post"},
    "/api/v1/integrations/telegram/link/status": {"get"},
    "/api/v1/integrations/telegram/link": {"delete"},
}


def test_committed_openapi_contract_is_current() -> None:
    committed = json.loads(SPEC_PATH.read_text(encoding="utf-8"))

    assert committed == app.openapi(), (
        "docs/openapi.json is stale; regenerate it with `uv run python -m scripts.export_openapi`."
    )


def test_agent_endpoints_and_security_are_published() -> None:
    spec = app.openapi()
    paths = spec["paths"]

    for path, methods in EXPECTED_AGENT_METHODS.items():
        assert path in paths, f"Missing agent path {path}"
        for method in methods:
            assert method in paths[path], f"Missing {method.upper()} {path}"

    assert paths["/api/v1/agent/context"]["get"]["security"] == [{"AgentServiceToken": []}]
    assert paths["/api/v1/agent/expense-drafts"]["post"]["security"] == [{"AgentServiceToken": []}]
    assert paths["/api/v1/integrations/telegram/link/start"]["post"]["security"] == [
        {"UserJWT": []}
    ]
    assert paths["/api/v1/integrations/telegram/link/complete"]["post"]["security"] == [
        {"AgentServiceToken": []}
    ]
    assert paths["/api/v1/integrations/telegram/link/status"]["get"]["security"] == [
        {"UserJWT": []}
    ]

    schemes = spec["components"]["securitySchemes"]
    assert set(schemes) >= {"UserJWT", "AgentServiceToken"}
    assert schemes["UserJWT"].get("scheme") == "bearer"
    assert schemes["AgentServiceToken"].get("scheme") == "bearer"


def test_agent_payload_schemas_are_published() -> None:
    schemas = app.openapi()["components"]["schemas"]

    for name in (
        "AgentContext",
        "AgentGroup",
        "AgentMember",
        "AgentPreset",
        "AgentUser",
        "DuplicateCandidate",
        "ExpenseDraftCreate",
        "ExpenseDraftRead",
        "ExpensePreview",
        "ExpenseRead",
        "TelegramLinkCompleteRead",
        "TelegramLinkStart",
        "TelegramLinkStatus",
    ):
        assert name in schemas, f"Missing schema {name}"
