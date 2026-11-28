# Agent integration guide — external Telegram assistant

This repository exposes and validates the API used by the **separate Telegram assistant
project**. The assistant itself — Telegram transport, message handlers, inline keyboards,
receipt OCR/vision, natural-language understanding, LangGraph orchestration and conversation
state — lives in that other repository and is **not** implemented here.

## Ownership

| Concern | Owner |
| --- | --- |
| Web app / PWA, users, groups, invitations | SplitTogether |
| Expenses, splitting engine, balances, settlements | SplitTogether |
| Agent context, expense drafts, confirm/cancel, Telegram linking | SplitTogether |
| Telegram Bot API, webhook/polling, messages, commands, inline keyboards | Assistant project |
| Receipt OCR/vision, natural-language understanding, LangGraph, chat state | Assistant project |
| Calling the SplitTogether API | Assistant project |

## API essentials

- Base URL: `https://split-together-app.web.app/api/v1` (local compose:
  `http://localhost:8080/api/v1`; Cloud Run direct:
  `https://splittogether-api-481920773593.europe-west1.run.app/api/v1`).
- All responses use the envelope `{"data": ..., "meta": {"request_id": "..."}}`; errors use
  `{"error": {"code", "message", "details", "request_id"}}`.
- Money is integer minor units plus an ISO-4217 currency code. The assistant must not send
  decimal amounts or compute splits itself.
- The OpenAPI contract is committed at [`openapi.json`](openapi.json). Regenerate it with
  `cd backend && uv run python -m scripts.export_openapi`.

## Credentials

| Caller | Header |
| --- | --- |
| Web user (link start/status/unlink) | `Authorization: Bearer <Firebase ID token>` |
| Assistant (all `/agent/*`, link complete) | `Authorization: Bearer $AGENT_SERVICE_TOKEN` and `X-Telegram-User-Id: <numeric id>` |

The assistant token is provisioned as a secret (`AGENT_SERVICE_TOKEN`) and must never be
embedded in client code. The service token is verified before the Telegram id is trusted, and
the id is resolved to a linked account server-side. Assistant request bodies never select the
acting application user.

## Account linking

1. A signed-in user triggers `POST /integrations/telegram/link/start` from the web app. The
   response contains a one-time `token` and `expires_at` (10 minutes, single use, hashed at
   rest).
2. The user passes that token to the assistant. The assistant calls
   `POST /integrations/telegram/link/complete` with its service token, the Telegram id header,
   and `{"token": "<one-time token>"}`.
3. `GET /integrations/telegram/link/status` and `DELETE /integrations/telegram/link` are
   user-authenticated operations for the web app. Unlinking revokes the link and allows
   relinking later.

```bash
# Assistant completes a link
curl -s -X POST "$API_URL/integrations/telegram/link/complete" \
  -H "Authorization: Bearer $AGENT_SERVICE_TOKEN" \
  -H "X-Telegram-User-Id: 123456789" \
  -H "Content-Type: application/json" \
  -d '{"token":"<one-time-token>"}'
```

Relevant errors: `LINK_TOKEN_NOT_FOUND`, `LINK_TOKEN_USED`, `LINK_TOKEN_EXPIRED`,
`TELEGRAM_ALREADY_LINKED`, `TELEGRAM_NOT_LINKED` (agent call before linking).

## Agent context

`GET /agent/context` returns the linked user, their active groups (archived groups excluded),
active members, and group-visible split presets:

```json
{
  "data": {
    "telegram_linked_user": {"id": "usr_1", "display_name": "Alex", "default_currency": "EUR"},
    "groups": [
      {
        "id": "grp_1",
        "name": "Portugal Trip",
        "currency": "EUR",
        "members": [{"id": "usr_1", "name": "Alex"}, {"id": "usr_2", "name": "Ana"}],
        "presets": [{"id": "preset_1", "name": "Everyone", "split": {"method": "equal", "participant_user_ids": ["usr_1", "usr_2"]}}]
      }
    ]
  },
  "meta": {"request_id": "..."}
}
```

## Expense drafts

Create a draft with the same expense shape as the web API:

```json
POST /api/v1/agent/expense-drafts
{
  "group_id": "grp_1",
  "expense": {
    "description": "Dinner at Casa Pepe",
    "amount_minor": 18640,
    "currency": "EUR",
    "category": "food_drink",
    "expense_date": "2026-11-28",
    "payer_allocations": [{"user_id": "usr_1", "amount_minor": 18640}],
    "split": {"method": "equal", "participant_user_ids": ["usr_1", "usr_2"]},
    "notes": "Receipt extracted by the assistant"
  },
  "receipt_extraction": {"merchant": "Casa Pepe", "total_minor": 18640, "confidence": 0.93},
  "source": {"type": "telegram", "message_id": "tg_msg_123"}
}
```

- The draft is validated by the same preview service as the web app; invalid payloads return
  `422 VALIDATION_ERROR` with field/reason details.
- Drafts are `pending`, expire after `AGENT_DRAFT_EXPIRY_MINUTES` (default 15 minutes), and
  include `preview.allocations`, `preview.validation` and `duplicate_candidates` (same amount
  within ±1 day in the group).
- `GET /agent/expense-drafts/{id}` returns the draft and lazily marks it `expired`.
- `POST /agent/expense-drafts/{id}/confirm` takes **no new payload**. It commits the stored,
  validated draft. Replaying the same call returns the original expense with `200` (the first
  commit also responds `200`), so the assistant can retry safely.
- `POST /agent/expense-drafts/{id}/cancel` is idempotent while pending. Confirming a cancelled
  or expired draft returns `409 DRAFT_CANCELLED` / `409 DRAFT_EXPIRED`.
- Confirm fails with `409 GROUP_ARCHIVED` or `404 GROUP_NOT_FOUND` if group access changed
  since the draft was created; the draft stays pending and can be cancelled.
- Draft creation itself is **not** idempotent: do not retry a create call blindly without
  first checking whether the previous response was received.
- `receipt_extraction` and `source` are stored as supplied metadata; this API does not store
  receipt images.

## Error contract

| HTTP | Code examples | Meaning |
| --- | --- | --- |
| 401 | `UNAUTHENTICATED`, `INVALID_AGENT_TOKEN`, `INVALID_TELEGRAM_ID` | Missing/invalid user or service credentials |
| 403 | `TELEGRAM_NOT_LINKED` | Service credentials valid, Telegram id not linked |
| 404 | `DRAFT_NOT_FOUND`, `GROUP_NOT_FOUND`, `LINK_TOKEN_NOT_FOUND` | Resource missing or not visible to the linked user |
| 409 | `DRAFT_EXPIRED`, `DRAFT_CANCELLED`, `GROUP_ARCHIVED`, `TELEGRAM_ALREADY_LINKED`, `LINK_TOKEN_USED/EXPIRED` | State conflict |
| 422 | `VALIDATION_ERROR` | Invalid expense/split config; see `details` |
| 429 | — | Rate limiting is not implemented yet |
| 500 | `INTERNAL_ERROR` | Return `request_id` when reporting |

## Contract validation

- Black-box consumer tests live in `backend/tests/contract/` and exercise link → context →
  draft → confirm/replay → cancel/expiry, auth failures, isolation, duplicate hints and
  validation from the assistant's perspective.
- `backend/tests/contract/test_openapi_contract.py` fails if [`openapi.json`](openapi.json)
  drifts from the application.
- Run the black-box harness against a running deployment:

```bash
cd backend
uv run python -m scripts.agent_contract_check \
  --api-url http://localhost:8080/api/v1 \
  --agent-token "$AGENT_SERVICE_TOKEN" \
  --telegram-id 123456789 \
  --user-token "$USER_JWT"
```

The harness links the account when needed, creates and confirms a 1-minor-unit draft, verifies
idempotent replay, deletes that test expense when a user token is available, then cancels a
second draft. Use `--keep-expense` to leave the test expense in place.

## Production validation

M7 validated the contract against local Docker Compose. M8 validated the same flow against the
production deployment (`https://split-together-app.web.app/api/v1`):

1. The API and web app are deployed with a production `AGENT_SERVICE_TOKEN` stored in Secret
   Manager and never in this repository.
2. The external assistant project must obtain the same token through its own secret store.
3. A disposable Firebase user and private EUR group were created for the check.
4. `agent_contract_check` verified linking, context, draft creation and preview reconciliation,
   confirmation, idempotent replay and cancellation, including error envelopes.
5. The disposable user, group, expense, drafts and Telegram link were removed afterwards.
6. No receipt images, chat content or payment data are stored by this API.

Before the assistant is connected for real users, rotate the agent token once, update both
secret stores, and rerun the harness against the production base URL.
