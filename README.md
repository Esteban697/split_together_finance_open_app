# SplitTogether

[![CI](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml/badge.svg)](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml)

A self-hosted, mobile-first shared-expense app for trips, households, couples and friend groups — with flexible splitting, deterministic balances and **no payment processing**.

> **Status: deployed.** The API runs on Google Cloud Run, the PWA on Firebase Hosting, and
> data on Neon PostgreSQL Free, with Firebase Authentication. See the
> [architecture](docs/deployment/architecture.md),
> [cost analysis](docs/deployment/cost-analysis.md),
> [deployment guide](docs/deployment/deployment-guide.md) and
> [operations runbook](docs/deployment/operations.md).

**Live app:** <https://split-together-app.web.app>

## Screenshots

| Home (mobile) | Group expenses (mobile) | Balances (mobile) |
| --- | --- | --- |
| <img src="docs/screenshots/home-mobile.png" width="240" alt="Home dashboard on a phone" /> | <img src="docs/screenshots/expenses-mobile.png" width="240" alt="Group expenses on a phone" /> | <img src="docs/screenshots/balances-mobile.png" width="240" alt="Balances and settlement suggestions on a phone" /> |

| Expense entry (desktop) | Balances (desktop) |
| --- | --- |
| <img src="docs/screenshots/expense-form-desktop.png" width="560" alt="Expense form with live split preview on desktop" /> | <img src="docs/screenshots/balances-desktop.png" width="560" alt="Group balances on desktop" /> |

## Why

SplitTogether replaces the daily-use essentials of Splitwise for a small circle of friends and family, without artificial free-tier limits or in-app payments. It records expenses, computes who owes whom and keeps an honest history. Money moves outside the app; SplitTogether only records that it happened.

## Features

- Groups, members, invitations, roles and archived groups
- English and Latin American Spanish UI, with a header flag toggle and persisted preference
- Optional group budgets and start/end dates, with deterministic budget progress and
  spending forecasts
- In-app “Needs attention” alerts for budget overruns, expiring budget periods, inactive open
  balances and new activity
- Privacy-safe AI observability logs for source, latency and fallback rates
- Expenses with equal, exact, percentage, weighted and itemized splits, live preview, categories, notes and soft delete
- Reusable split presets per group, created from the expense form and managed in group
  settings
- Deterministic group intelligence: pulse, factual insights and a group recap; the recap can
  include an AI-written qualitative summary that never computes financial values
- Expense suggestions: category rules, duplicate warnings and group split presets; optional
  Ollama Cloud category classification behind a feature flag
- Deterministic balances with optimized settlement plans for small groups, plus settlement
  history
- Service-authenticated Telegram agent API: linked context, validated expense drafts, one-time confirm/cancel and account linking
- A stable JSON API shared by the web app and an optional Telegram assistant
- Self-hosted and free-tier deployable: containerised API, static PWA, managed Postgres

## Stack

| Layer | Choice |
| ----- | ------ |
| Web | React + TypeScript + Vite + Tailwind CSS |
| API | Python 3.13 + FastAPI |
| Domain | Pure Python services (framework-independent split/balance logic) |
| Data | PostgreSQL + SQLAlchemy 2 + Alembic |

## Quickstart (Docker)

```bash
docker compose up --build
```

- Web: <http://localhost:8080>
- API docs: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

The API runs pending migrations on start. The compose file uses **development-only** database and JWT credentials. Never reuse them anywhere real.

Open <http://localhost:8080>. Without Firebase configuration, the web app uses
**development sign-in**: mint a token below and paste it into the sign-in screen.

### Try the API locally

Mint a development token (this prints a JWT for the local dev secret):

```bash
docker compose exec api python -m scripts.mint_dev_token --name "Alex" --email alex@example.com
```

Then:

```bash
TOKEN="<paste the token>"

curl -s http://localhost:8000/api/v1/me -H "Authorization: Bearer $TOKEN"

curl -s -X POST http://localhost:8000/api/v1/groups \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Portugal Trip","currency":"EUR"}'
```

Every response uses the envelope `{"data": ..., "meta": {"request_id": ...}}`; errors use
`{"error": {"code": ..., "message": ..., "details": [], "request_id": ...}}`.

## Authentication

- **Production:** Firebase Authentication issues ID tokens. Set `AUTH_MODE=firebase` and
  `FIREBASE_PROJECT_ID`; the API validates the RS256 signature with Google's public
  certificates and checks issuer, audience, expiry and subject. Firebase UIDs map to stable
  UUID application users through `users.firebase_uid`.
- **Local development:** set `AUTH_MODE=dev` and sign HS256 tokens with `AUTH_JWT_SECRET`.
  Use `backend/scripts/mint_dev_token.py` to create them.
- The backend provisions the local profile on first request and keeps all authorization in
  FastAPI. Clients never send user ids in mutation bodies.

## Web app

- Mobile-first SPA with a persistent bottom navigation and a responsive desktop layout.
- Pages: sign-in, home dashboard, groups, group detail with Expenses / Balances / Members /
  Settings tabs, expense entry and edit with live server-side preview, expense detail,
  invite acceptance, activity and profile.
- **Auth modes:** if `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`,
  `VITE_FIREBASE_PROJECT_ID` and `VITE_FIREBASE_APP_ID` are present at build time, the app uses
  Firebase email/password auth with password reset and email verification. Otherwise local
  development shows a development-token form. Production builds require Firebase and never
  fall back to the development form.
- The PWA manifest and icons are included (`public/manifest.webmanifest`); offline caching
  via a service worker is not implemented yet.
- UI decisions: no global state library or data-fetching framework — a small typed API client
  and `useAsync` hook keep the bundle lean. Money is always rendered from integer minor units.

## Production deployment

- **Web:** Firebase Hosting at <https://split-together-app.web.app>, with `/api/**` rewritten
  to Cloud Run.
- **API:** Cloud Run service `splittogether-api` in `europe-west1`, 0–3 instances,
  1 vCPU / 512 MiB, scale-to-zero. Migrations run as the separate
  `splittogether-migrate` Cloud Run job.
- **Data:** Neon PostgreSQL Free in AWS `eu-central-1`, pooled connection for the API and a
  direct connection for migrations.
- **Auth:** Firebase email/password; the API verifies ID tokens and maps Firebase UIDs to
  stable application UUIDs.
- **Deploys:** the manual **Deploy production** GitHub Actions workflow uses Workload
  Identity Federation (no service-account keys), runs checks, pushes an image, migrates,
  deploys both tiers and smoke-tests production.
- **Cost:** designed for €0/month within free tiers, with a €10/month project-scoped budget
  alert. No Cloud SQL, NAT, load balancer, cluster or backup bucket.

Details: [architecture](docs/deployment/architecture.md) ·
[cost analysis](docs/deployment/cost-analysis.md) ·
[deployment guide](docs/deployment/deployment-guide.md) ·
[operations](docs/deployment/operations.md).

## API (v1)

| Method | Endpoint | Access |
| ------ | -------- | ------ |
| GET / PATCH | `/api/v1/me` | Authenticated |
| GET / POST | `/api/v1/groups` | Authenticated |
| GET / PATCH | `/api/v1/groups/{group_id}` | Member / Admin |
| POST | `/api/v1/groups/{group_id}/archive` | Admin |
| GET | `/api/v1/groups/{group_id}/members` | Member |
| DELETE | `/api/v1/groups/{group_id}/members/{user_id}` | Admin |
| GET | `/api/v1/groups/{group_id}/invite-candidates?q=` | Admin |
| GET / POST | `/api/v1/groups/{group_id}/invitees` | Admin |
| DELETE | `/api/v1/groups/{group_id}/invitees/{invitation_id}` | Admin |
| GET | `/api/v1/me/invitations` | Authenticated |
| POST | `/api/v1/me/invitations/{invitation_id}/accept` | Invited user |
| POST | `/api/v1/me/invitations/{invitation_id}/decline` | Invited user |
| POST | `/api/v1/groups/{group_id}/invitations` | Admin; legacy link invite |
| DELETE | `/api/v1/groups/{group_id}/invitations/{invitation_id}` | Admin; legacy link invite |
| POST | `/api/v1/invitations/accept` | Authenticated; legacy token in body |
| GET / POST | `/api/v1/groups/{group_id}/expenses` | Member |
| POST | `/api/v1/groups/{group_id}/expenses/preview` | Member |
| GET / PATCH / DELETE | `/api/v1/expenses/{expense_id}` | Member / Creator or admin |
| GET / POST | `/api/v1/groups/{group_id}/split-presets` | Member |
| DELETE | `/api/v1/groups/{group_id}/split-presets/{preset_id}` | Creator or admin |
| GET | `/api/v1/groups/{group_id}/balances` | Member |
| GET | `/api/v1/groups/{group_id}/settlements/suggestions` | Member |
| GET / POST | `/api/v1/groups/{group_id}/settlements` | Member |
| GET | `/api/v1/agent/context` | Agent service |
| POST | `/api/v1/agent/expense-drafts` | Agent service |
| GET | `/api/v1/agent/expense-drafts/{draft_id}` | Agent service |
| POST | `/api/v1/agent/expense-drafts/{draft_id}/confirm` | Agent service |
| POST | `/api/v1/agent/expense-drafts/{draft_id}/cancel` | Agent service |
| POST | `/api/v1/integrations/telegram/link/start` | User JWT |
| POST | `/api/v1/integrations/telegram/link/complete` | Agent service |
| GET | `/api/v1/integrations/telegram/link/status` | User JWT |
| DELETE | `/api/v1/integrations/telegram/link` | User JWT |

Invite tokens are opaque, single-use, stored only as SHA-256 hashes and expire after 7 days
(configurable up to `INVITATION_MAX_EXPIRY_DAYS`). Non-members receive `404` for group
resources so private groups do not leak their existence. Removing a member deactivates the
membership and keeps the historical row.

## Expenses and splits

- Amounts are integer minor units (cents for EUR) with the group's ISO-4217 currency.
  An expense currency must match the group currency; the group currency locks once any
  expense exists.
- `payer_allocations` support one or many payers, but must total the expense amount.
- **Equal split:** `divmod(amount, participants)`; the remainder cents go to the lowest
  participant UUIDs, so the result is deterministic and independent of request order.
- **Exact split:** user-supplied shares must be non-negative and total the expense amount.
- **Percentage split:** basis points must total 10000 (100%); shares use largest-remainder
  rounding with ties resolved by the lowest UUIDs.
- **Weighted split:** positive weights only; shares use the same largest-remainder rule.
- **Itemized split:** items must total the expense amount, and each item is split equally
  among its assignees (remainder to lowest UUIDs) before per-person totals are summed.
- **Split presets:** a group can store named, group-visible split configurations. Presets are
  validated at creation, participants must be active members, names are unique per group,
  and only the creator or an admin can delete one.
- `POST .../expenses/preview` performs the same validation without persisting anything.
- Mutating expense requests accept an `Idempotency-Key` UUID header. Replays return the
  original expense with `200` (first creation is `201`), and a unique constraint guards
  against concurrent duplicates.
- Deletion is a soft delete: the row and its allocation snapshots remain, but the expense
  disappears from reads and lists. Only the creator or a group admin may edit or delete.
- Expense lists use cursor pagination (`limit`, `cursor`) with filters for category, date
  range, description text, payer and participant.

## Balances and settlements

- Net balance = paid − shares + settlements sent − settlements received. Positive means the
  group owes the member. Sending a settlement reduces the sender's debt; receiving one
  reduces the recipient's credit. (The specification's prose lists the opposite settlement
  signs, which would double-count debt; SplitTogether uses the economically correct
  direction.)
- Balances always sum to zero. Soft-deleted expenses are excluded. Removed members with a
  non-zero balance remain visible as `removed` and can still be settled.
- Suggestions use a deterministic greedy algorithm — largest debt and largest credit first,
  ties broken by UUID — and are advisory only. They never move money.
- Recording a settlement requires both users to have a membership row (active or removed), a
  positive amount, and it cannot exceed either party's outstanding debt or credit.
  Settlement records describe transfers made outside the app.
- Settlement history is cursor-paginated, newest first.

## Telegram agent integration (external assistant)

The Telegram assistant is a **separate project** and is not implemented in this repository.
This repository owns the agent-facing API it consumes; the full handoff is in
[`docs/agent-integration.md`](docs/agent-integration.md) and the machine-readable contract in
[`docs/openapi.json`](docs/openapi.json).

The agent API uses a distinct service credential, never a user JWT:

```
Authorization: Bearer $AGENT_SERVICE_TOKEN
X-Telegram-User-Id: 123456789
```

- The backend verifies the service token, resolves the Telegram id through `telegram_links`, and
  acts as that linked user. Agent request bodies never choose the acting application user.
- **Linking:** a signed-in user calls `POST /integrations/telegram/link/start`, receives a
  one-time token (hashed at rest, 10-minute expiry) and passes it to the bot. The bot calls
  `link/complete` with the service token and the Telegram id. Unlinking revokes the link; the
  same Telegram account can link again later.
- **Context:** `GET /agent/context` returns the linked user, their active groups, active
  members and group-visible split presets.
- **Drafts:** `POST /agent/expense-drafts` validates through the same preview service as the
  web app and stores the validated payload plus preview. Drafts expire after 15 minutes.
  The response includes duplicate candidates (same amount within ±1 day in the group).
- **Confirm/cancel:** `confirm` takes no new financial payload and commits the stored draft,
  using an idempotency key so retries return the original expense. `cancel` is idempotent.
  Confirming after expiry or cancellation is rejected.
- **Contract validation:** black-box consumer tests simulate the external assistant end to
  end; `docs/openapi.json` is checked for drift; `scripts/agent_contract_check.py` runs the
  same flow against local compose or staging.
- Configure `AGENT_SERVICE_TOKEN` (compose uses a development-only value; production startup
  refuses it). The assistant itself lives in its own repository; this repository never adds
  bot transport, webhook/polling, OCR, LangGraph or chat state.

## Local development (without Docker)

Backend:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Create `backend/.env` from [`.env.example`](.env.example) (or export the variables) before
starting the API.

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Run checks exactly as CI does:

```bash
cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
cd frontend && npm run lint && npm run build
```

Tests use an in-memory SQLite database and mint their own HS256 tokens; they do not need
Postgres or Firebase. Split and balance math have Hypothesis property tests in addition to
the API integration suite. Migrations are verified against Postgres through Docker Compose.
The external-assistant contract has a black-box consumer suite in `backend/tests/contract/`,
an OpenAPI freshness check, and a runnable harness; the production deployment is validated by
the smoke checks in the deploy workflow.

The lock-sensitive races have dedicated PostgreSQL tests in
`backend/tests/test_concurrency_postgres.py`. SQLite ignores `SELECT ... FOR UPDATE`, so these
are skipped unless `TEST_POSTGRES_URL` points at a disposable database whose name contains
`test`:

```bash
docker compose up -d db
docker compose exec -T db createdb -U splittogether splittogether_test
cd backend
TEST_POSTGRES_URL='postgresql+psycopg://splittogether:splittogether_dev@localhost:5432/splittogether_test' \
APP_ENV=test AUTH_MODE=dev AUTH_JWT_SECRET='test-secret-for-splittogether-api-tests-0123456789' \
uv run pytest tests/test_concurrency_postgres.py
```

CI runs the same suite in the `PostgreSQL concurrency` job.

A committed Playwright end-to-end flow (`frontend/e2e/`) runs against the Docker Compose
stack at a mobile viewport. It signs in with a development token, creates a group, adds an
expense and checks for horizontal overflow and console errors. CI runs it in the `E2E` job.

```bash
docker compose up -d --build
cd frontend
npm run test:e2e:install
export E2E_DEV_TOKEN="$(docker compose -f ../docker-compose.yml exec -T api \
  python -m scripts.mint_dev_token --name 'E2E Alex' --email e2e@example.com)"
npm run test:e2e
```

Screenshots from manual mobile and desktop validation are in
[`docs/screenshots`](docs/screenshots).

## Repository layout

```
backend/     FastAPI app, auth, models, services, tests, Alembic migrations
frontend/    React PWA
docs/        Project documentation, deployment runbooks, agent handoff and OpenAPI contract
infra/       Firebase Hosting REST deploy script and Artifact Registry cleanup policy
.github/     CI and manual production deploy workflows
```

## Roadmap

| Milestone | Scope |
| --------- | ----- |
| M0 | Repo foundation: containers, config, CI, skeleton |
| M1 | Auth, profiles, groups, membership, invitations |
| M2 | Expense CRUD, categories, equal and exact splits |
| M3 | Percentage, weighted and itemized splits; split presets |
| M4 | Balances, settlement suggestions and settlement records |
| M5 | Dashboard, group detail, expense flows, responsive PWA |
| M6 | Agent API: context, drafts, confirm/cancel, account linking |
| M7 | External integration contract validation (assistant lives in a separate repository) |
| M8 | GCP/Firebase deployment with Neon PostgreSQL, monitoring, validation and operations |
## Principles

- Money is stored as integer minor units (e.g. cents) with an ISO-4217 currency code — never floating point.
- Every split method is deterministic and covered by tests. The sum of allocations always equals the expense total.
- An LLM may interpret intent, but it is never the calculation authority.
- API and web client share the same application services; clients never write to the database directly.

## License

[MIT](LICENSE)

## Disclaimer

SplitTogether is a personal open-source project. It does not process payments, hold funds, or connect to bank accounts. Settlement records are notes about transfers that happened elsewhere.
