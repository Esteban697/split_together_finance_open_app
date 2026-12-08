# CLAUDE.md — SplitTogether

Guidance for Claude Code when working in this repository. Read it before every task.

## Project

SplitTogether is a self-hosted, mobile-first shared-expense app (PWA + JSON API) for small private groups. It records expenses, computes deterministic balances and suggests settlements. It never processes payments.

The canonical product/technical specification lives **locally only** as `SplitTogether_Product_Technical_Specification.html` (gitignored). This repository is public: do not commit, quote or derive personal data from it.

## Repository boundary (important)

The Telegram bot / AI expense agent is a **separate project** and is not part of this
repository. It consumes the API exposed here. Never add Telegram transport, webhook/polling,
update or message handlers, commands, inline keyboards, chat UI/formatting, LangGraph
orchestration, receipt OCR/vision workflows or Telegram conversation state to this repository.

This repository owns: the web app/PWA, auth and users, groups, expenses, splitting, balances
and settlements, persistence, the backend API, agent-facing endpoints (context, drafts,
confirm/cancel, account linking), and the contract, documentation and tests for that API.
M7 means **external integration contract validation** — not building the assistant.

The handoff lives in [`docs/agent-integration.md`](docs/agent-integration.md); the generated
contract is [`docs/openapi.json`](docs/openapi.json); black-box consumer tests are in
`backend/tests/contract/`.

## Repository layout

```
backend/   FastAPI app, auth, models, services, tests, Alembic migrations, dev scripts
frontend/  React + TypeScript + Vite + Tailwind PWA
docs/      Public documentation and deployment runbooks
infra/     Firebase Hosting REST deploy script, Artifact Registry cleanup policy
.github/   CI and manual production deploy workflows
```

Backend modules:

```
app/auth/      token verification, current-user dependency
app/domain/    framework-independent split math and domain constants
app/models/    SQLAlchemy models (users, groups, invitations, expenses, allocations,
               presets, settlements, telegram links/tokens, expense drafts)
app/schemas/   Pydantic request/response models (camel-free snake_case)
app/services/  application services; all authorization and state changes live here
app/api/v1/    thin HTTP routers
app/core/      settings, error types, response envelope
```

Frontend modules:

```
src/auth/       AuthProvider and context (Firebase password auth or dev-token sign-in)
src/lib/        typed API client, shared types, money/date formatting, useAsync/useGroups
src/components/ AppShell, UI primitives, group cards/dialogs, expense row, icons
src/pages/      route screens; group tabs live in src/pages/group/
```

Frontend conventions:

- Routes: `/`, `/groups`, `/groups/:id` (tab query), expense new/detail/edit, `/invite/:token`,
  `/activity`, `/profile`. Auth-protected routes render the sign-in page until a token works.
- All API calls go through `src/lib/api.ts`; pages never call `fetch` directly. It unwraps the
  success envelope and raises `ApiError` with status/code/details; show messages through
  `errorMessage`.
- Expense previews must use the API preview endpoint — never reimplement split math in the UI.
  Money inputs parse to minor units using the currency's fraction digits.
- Auth: Firebase Authentication when `AUTH_MODE=firebase` and `VITE_FIREBASE_*` are
  configured; otherwise local development uses `AUTH_MODE=dev` and the development-token form.
  Production builds must never fall back to dev tokens. Firebase UIDs map to
  `users.firebase_uid`; application user IDs remain UUIDs.
- Styling uses Tailwind theme tokens (`night`, `mint`) and the primitives in
  `src/components/ui.tsx`; keep layouts responsive down to 360px.
- The PWA manifest and icons exist; offline caching/service worker is deferred.
- Split presets can be saved from the expense form and viewed/deleted in group Settings.

## Commands

Backend (run inside `backend/`):

| Task | Command |
| ---- | ------- |
| Install deps | `uv sync` |
| Dev server | `uv run uvicorn app.main:app --reload --port 8000` |
| Lint | `uv run ruff check .` |
| Format check | `uv run ruff format --check .` |
| Type check | `uv run mypy` |
| Tests | `uv run pytest` |
| Dev token | `uv run python -m scripts.mint_dev_token --name "Alex" --email alex@example.com` |
| Migration | `uv run alembic revision --autogenerate -m "..."` then `uv run alembic upgrade head` |
| Export OpenAPI | `uv run python -m scripts.export_openapi` (add `--check` to verify) |
| Agent contract check | `uv run python -m scripts.agent_contract_check --agent-token "$AGENT_SERVICE_TOKEN" --telegram-id <id> --user-token "$USER_JWT" --api-url http://localhost:8080/api/v1` |

Alembic reads `DATABASE_URL` and `AUTH_JWT_SECRET` from the environment / `.env`; running a
migration therefore needs valid auth settings. For local compose use
`postgresql+psycopg://splittogether:splittogether_dev@localhost:5432/splittogether`.
For Neon, set `DATABASE_URL_UNPOOLED` for migrations and keep the pooled `DATABASE_URL` for
the API.

Frontend (run inside `frontend/`):

| Task | Command |
| ---- | ------- |
| Install deps | `npm ci` (or `npm install` when changing deps) |
| Dev server | `npm run dev` |
| Lint | `npm run lint` (oxlint) |
| Build | `npm run build` |

Full stack: `docker compose up --build` (web on :8080, API on :8000). The API container runs
`alembic upgrade head` before starting.

## Production deployment

Production is deployed and running on GCP, not provisioned from this repository by
Terraform:

- Web: <https://split-together-app.web.app> (Firebase Hosting, free `*.web.app`).
- API: Cloud Run `splittogether-api` in `europe-west1` (0–3 instances, 1 vCPU / 512 MiB,
  concurrency 20, public as required for Hosting rewrites; Firebase auth enforces access).
- Migrations: Cloud Run job `splittogether-migrate`, using the direct Neon URL. Never run
  production migrations from a laptop.
- Database: Neon PostgreSQL Free, AWS `eu-central-1`; pooled URL for the API, direct URL
  for Alembic, both in Secret Manager.
- Auth: Firebase email/password (`AUTH_MODE=firebase`), project `split-together-app`.
- Deploys: manual GitHub Actions workflow **Deploy production** (`.github/workflows/deploy.yml`)
  using Workload Identity Federation. It runs checks, builds/pushes the image, executes the
  migration job, deploys Cloud Run and Hosting, then smoke-tests. Trigger with
  `gh workflow run deploy.yml`.
- Budget: €10/month project-scoped alert; target is €0 within free tiers. Do not add paid
  always-on resources (Cloud SQL, NAT, load balancer, clusters, GCS backup buckets, minimum
  instances) without explicit approval.
- Production disables `/docs`, `/redoc` and `/openapi.json`; `/health` is the liveness route.
- Group intelligence facts are deterministic and read-only. The group recap may add a short
  AI-written qualitative narrative, but it receives only validated facts and never receives
  or calculates amounts, counts, percentages or settlement values. Group budgets and optional
  start/end dates feed a deterministic forecast; the model must never calculate it.
  Expense suggestions are advisory: category rules, duplicate warnings and split presets work
  without a model. Smart Alerts v1 is in-app only (no email/push/event platform) and derives
  from existing group, budget, balance and activity data. AI observability logs only feature,
  source, latency and fallback status; never descriptions, prompts, names or amounts. The
  optional Ollama Cloud classifier is disabled by default (`INTELLIGENCE_LLM_ENABLED=false`),
  never performs financial arithmetic, and must fall back cleanly when unavailable.
- Deployment details and runbooks: `docs/deployment/`.

## Authentication and API conventions

- Auth modes: `dev` uses HS256 `AUTH_JWT_SECRET`; `firebase` verifies Firebase ID tokens
  against `FIREBASE_PROJECT_ID` using Google's public certificates and checks
  issuer/audience/subject. Production requires `AUTH_MODE=firebase`.
- `get_current_user` verifies signature, issuer, audience and expiry, requires a UUID `sub`,
  and upserts the local profile. Never trust user ids from request bodies.
- Group access goes through `services.groups.require_membership`. Non-members receive
  `404 GROUP_NOT_FOUND` so resource existence does not leak; role failures are `403`.
- Admin-only: group settings, archive, invitations (create/revoke), member removal.
- Archived groups are read-only; mutations raise `409 GROUP_ARCHIVED`.
- Removing a member sets `status=removed` and keeps the row; never delete history.
- Never remove the last active admin (`409 LAST_ADMIN`).
- Invitation tokens are generated with `secrets.token_urlsafe(32)`, returned once, and stored
  only as SHA-256 hashes. Single use; default 7 days, capped by settings.
- Expense financial fields are validated only through `app.domain.splits`; services validate
  membership and persist the returned snapshot. Equal splits give remainder minor units to
  the lowest participant UUIDs (`divmod` + ascending UUID); exact shares and payer
  allocations must total the expense amount.
- Percentage splits use integer basis points totaling 10000; weighted splits use positive
  weights. Both allocate floors and distribute leftovers by largest fractional remainder,
  ties broken by lowest UUID. Itemized splits require items to total the expense and split
  each item equally among its assignees before summing per person.
- Split presets store a validated split config as JSON, are group-visible, and have unique
  names per group. Any member may create one; only the creator or a group admin may delete
  it; archived groups are read-only.
- Balances live in `services/balances.py`: a signed union of payer (+), share (−), settlement
  sent (+), settlement received (−). This is the economically correct direction — the
  specification's literal settlement signs invert them and would double-count debt. Net
  balances must sum to zero; removed members with a non-zero balance stay visible and can be
  settled.
- Settlement suggestions live in `app/domain/balances.py`: exact zero-sum partitioning for up
  to ten non-zero participants (minimum transfer count), with deterministic greedy fallback
  for larger groups. UUID tie-break; suggestions are advisory and never persist anything.
  Balances always sum to zero.
- Recorded settlements must involve historical group members (active or removed), be
  positive, and not exceed the payer's outstanding debt or the recipient's outstanding
  credit. Overpayment override is not implemented.
- Telegram agent endpoints authenticate with the service token (`AGENT_SERVICE_TOKEN`) plus
  `X-Telegram-User-Id`, and resolve the acting user through `telegram_links`. Agent bodies
  never choose the acting application user; payer/participant ids are still validated as
  active group members.
- Link tokens are random, stored only as SHA-256 hashes, single-use and expire after 10
  minutes. Partial unique indexes enforce one active link per user and per Telegram id;
  unlinking revokes the row and allows relinking.
- Expense drafts store the validated ExpenseCreate payload and preview JSON, expire after 15
  minutes, and expose duplicate hints (same amount within ±1 day). Confirm takes no financial
  payload, commits through `services.expenses.create_expense` with idempotency key
  `draft:{id}`, and replays return the original expense. Cancelled/expired drafts cannot be
  confirmed.
- Expense currency must match the group currency; changing the group currency is refused once
  any expense exists (`409 GROUP_CURRENCY_LOCKED`).
- Expense creation accepts an optional `Idempotency-Key` UUID header; a replay returns the
  original expense with `200` instead of `201`. A unique constraint closes the race.
- Expenses are soft-deleted: rows and allocation snapshots stay, reads return `404`, lists
  exclude them. Editing replaces payer/share snapshots; never mutate a share in place.
- Expense lists are cursor paginated; the cursor is opaque and encodes `created_at|id`.
- Successful responses use `Envelope[T]`: `{"data": ..., "meta": {"request_id": ...}}`.
- Errors use `{"error": {"code", "message", "details", "request_id"}}`. Raise `AppError`
  subclasses from services; never return raw `HTTPException` from routes. All responses
  carry `X-Request-ID`.
- Tests use in-memory SQLite with dependency-overridden sessions; production and migrations
  use PostgreSQL. Split math also has Hypothesis property tests. After changing models,
  generate a migration and verify `upgrade -> downgrade -> upgrade` against compose Postgres.

## Non-negotiable domain rules

- Money is integer minor units plus an ISO-4217 currency code. Never binary floating point.
- Every split method is deterministic, lives in a framework-independent domain service, and is covered by unit/property tests.
- Sum of allocations always equals the expense amount; remainder distribution is stable and documented (lowest participant UUIDs first).
- Persisted allocations are immutable snapshots taken at save time. Editing an expense replaces the snapshot; it never edits individual shares.
- Group net balances always sum to zero; no implicit FX conversion.
- An LLM may interpret intent but must never be the calculation authority. Agent endpoints commit server-validated drafts.
- API and web client call the same application services; clients never write to the database directly.

## Public repository hygiene

- Never commit `.env`, credentials, tokens, Firebase/Neon service credentials, Telegram IDs/chat content or receipt images with personal data.
- Keep `.env.example` limited to placeholder values; the committed dev JWT secret is local-only and production startup rejects it.
- Test fixtures use `example.com` emails and generic names (Alex, Bob, Sam). No real people, amounts or receipts.
- Do not log tokens, receipt payloads or chat content. Request IDs are fine.

## Workflow

- Implement one milestone at a time (M0–M8, see README). Do not jump ahead.
- M7 is contract validation for the external assistant, not the assistant itself. If a task
  involves Telegram message handling, OCR, LangGraph or chat state, it belongs in the other
  repository. Keep this API stable instead.
- Before coding: inspect the repo, present the milestone plan and the files likely to change.
- At milestone end: summarize changed files, tests run, known issues and next milestone — then wait for approval.
- Ask before adding major dependencies or changing architecture.
- Write tests before or alongside domain logic.
- Do not create migrations without explaining and testing them.
- Keep the API contract (OpenAPI) and docs in sync as endpoints evolve.
- Run lint, type checks and tests before claiming something is done.

## Code style

- Backend: Python 3.13, FastAPI, SQLAlchemy 2.x, pydantic-settings, full type hints (mypy strict), ruff formatted.
- Frontend: React function components, TypeScript strict, no `any`, Tailwind for styling.
- Prefer small, feature-oriented modules over clever abstractions.
