"""Black-box contract check for the external Telegram assistant integration.

This script simulates the separate assistant project. It only uses the public
HTTP API: it links the Telegram account when a user token is supplied, reads
the agent context, creates and confirms a draft, verifies idempotent replay,
cleans up the test expense when possible, and cancels a second draft.

Usage (from backend/):

    uv run python -m scripts.agent_contract_check \
        --agent-token "$AGENT_SERVICE_TOKEN" \
        --telegram-id 123456789 \
        --user-token "$USER_JWT" \
        [--api-url http://localhost:8080/api/v1] \
        [--group-id <group-id>] \
        [--keep-expense]
"""

import argparse
import json
import os
import sys
from datetime import date
from typing import Any
from urllib import error, request


class ContractError(RuntimeError):
    pass


def _call(
    method: str,
    url: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)

    http_request = request.Request(url, data=data, headers=headers, method=method)
    try:
        with request.urlopen(http_request, timeout=20) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {"raw": raw}
        return exc.code, payload


def _require(condition: bool, message: str, payload: Any = None) -> None:
    if not condition:
        raise ContractError(f"{message}: {json.dumps(payload, default=str)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the SplitTogether external-assistant contract check."
    )
    parser.add_argument(
        "--api-url",
        default="http://localhost:8080/api/v1",
        help="API base URL including /api/v1.",
    )
    parser.add_argument(
        "--agent-token",
        default=os.environ.get("AGENT_SERVICE_TOKEN"),
        help="Service token for the agent API (defaults to AGENT_SERVICE_TOKEN).",
    )
    parser.add_argument("--telegram-id", type=int, required=True)
    parser.add_argument(
        "--user-token",
        default=os.environ.get("USER_TOKEN"),
        help="User JWT used to start linking and clean up the test expense.",
    )
    parser.add_argument("--group-id", default=None)
    parser.add_argument(
        "--keep-expense",
        action="store_true",
        help="Do not delete the confirmed test expense.",
    )
    args = parser.parse_args()

    if not args.agent_token:
        raise ContractError("Missing agent token. Pass --agent-token or AGENT_SERVICE_TOKEN.")
    api_url = args.api_url.rstrip("/")
    telegram_headers = {"X-Telegram-User-Id": str(args.telegram_id)}

    def agent_call(
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, Any]:
        return _call(
            method,
            f"{api_url}{path}",
            token=args.agent_token,
            body=body,
            extra_headers=telegram_headers,
        )

    linked_by_script = False
    if args.user_token:
        status, payload = _call(
            "POST",
            f"{api_url}/integrations/telegram/link/start",
            token=args.user_token,
        )
        if status == 201:
            link_token = payload["data"]["token"]
            complete_status, complete_payload = agent_call(
                "POST",
                "/integrations/telegram/link/complete",
                {"token": link_token},
            )
            _require(complete_status == 200, "link/complete failed", complete_payload)
            linked_by_script = True
        else:
            code = payload.get("error", {}).get("code")
            _require(
                status == 409 and code == "TELEGRAM_ALREADY_LINKED",
                "link/start failed",
                payload,
            )

    status, context_payload = agent_call("GET", "/agent/context")
    _require(status == 200, "agent/context failed", context_payload)
    context = context_payload["data"]
    linked_user = context["telegram_linked_user"]
    groups = context["groups"]
    _require(bool(groups), "linked user has no groups")

    if args.group_id:
        group = next((item for item in groups if item["id"] == args.group_id), None)
        _require(group is not None, f"group {args.group_id} not visible to the linked user")
    else:
        group = groups[0]

    expense = {
        "description": f"Agent contract check {date.today().isoformat()}",
        "amount_minor": 1,
        "currency": group["currency"],
        "category": "other",
        "expense_date": date.today().isoformat(),
        "payer_allocations": [{"user_id": linked_user["id"], "amount_minor": 1}],
        "split": {
            "method": "equal",
            "participant_user_ids": [linked_user["id"]],
        },
    }
    draft_body = {
        "group_id": group["id"],
        "expense": expense,
        "source": {"type": "contract-check"},
    }

    status, draft_payload = agent_call("POST", "/agent/expense-drafts", draft_body)
    _require(status == 201, "draft creation failed", draft_payload)
    draft = draft_payload["data"]
    _require(draft["status"] == "pending", "draft is not pending", draft)
    _require(
        draft["preview"]["validation"]["total_shares_minor"] == 1,
        "draft preview did not reconcile",
        draft["preview"],
    )

    status, confirm_payload = agent_call("POST", f"/agent/expense-drafts/{draft['id']}/confirm")
    _require(status == 200, "draft confirmation failed", confirm_payload)
    expense_created = confirm_payload["data"]
    _require(
        expense_created["created_by"] == linked_user["id"],
        "expense was not created by the linked user",
        expense_created,
    )

    status, replay_payload = agent_call("POST", f"/agent/expense-drafts/{draft['id']}/confirm")
    _require(status == 200, "confirm replay failed", replay_payload)
    replay = replay_payload["data"]
    _require(
        replay["id"] == expense_created["id"],
        "confirm replay returned a different expense",
        replay,
    )

    cleanup = "skipped"
    if args.user_token and not args.keep_expense:
        status, payload = _call(
            "DELETE",
            f"{api_url}/expenses/{expense_created['id']}",
            token=args.user_token,
        )
        _require(status == 200, "test expense cleanup failed", payload)
        cleanup = "deleted"

    status, second_draft_payload = agent_call("POST", "/agent/expense-drafts", draft_body)
    _require(status == 201, "second draft creation failed", second_draft_payload)
    second_draft = second_draft_payload["data"]

    status, cancel_payload = agent_call(
        "POST", f"/agent/expense-drafts/{second_draft['id']}/cancel"
    )
    _require(status == 200, "draft cancellation failed", cancel_payload)
    _require(
        cancel_payload["data"]["status"] == "cancelled",
        "draft did not become cancelled",
        cancel_payload,
    )

    print(
        json.dumps(
            {
                "ok": True,
                "linked_by_script": linked_by_script,
                "linked_user": linked_user["display_name"],
                "groups": len(groups),
                "group_used": group["name"],
                "draft_id": draft["id"],
                "confirmed_expense_id": expense_created["id"],
                "replay_id": replay["id"],
                "cancelled_draft_id": second_draft["id"],
                "cleanup": cleanup,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except ContractError as exc:
        print(f"Contract check failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    except OSError as exc:
        print(f"Contract check could not reach the API: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
