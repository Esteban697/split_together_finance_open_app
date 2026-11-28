# SplitTogether

[![CI](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml/badge.svg)](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml)

A self-hosted, mobile-first shared-expense app for trips, households, couples and friend groups — with flexible splitting, deterministic balances and **no payment processing**.

> **Status: M1 — auth, groups and invitations.** The API covers profiles, groups, membership, roles and invite links. The web app is still a shell; the full UI arrives in M5.

## Why

SplitTogether replaces the daily-use essentials of Splitwise for a small circle of friends and family, without artificial free-tier limits or in-app payments. It records expenses, computes who owes whom and keeps an honest history. Money moves outside the app; SplitTogether only records that it happened.

## Features (target)

- Groups, members, invitations, roles and archived groups
- Expenses with multiple split methods: equal, exact amounts, percentages, weighted shares and itemized bills
- Deterministic balances and suggested settlements
- A stable JSON API shared by the web app and an optional Telegram assistant
- Self-hosted and low-cost: containerised API + web, managed Postgres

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
- Health: <http://localhost:8000/healthz>

The API runs pending migrations on start. The compose file uses **development-only** database and JWT credentials. Never reuse them anywhere real.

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

- **Production:** Supabase Auth issues access tokens. Set `AUTH_ISSUER` (for example
  `https://<project-ref>.supabase.co/auth/v1`), `AUTH_AUDIENCE=authenticated` and
  `AUTH_JWKS_URL` so the API verifies asymmetric signatures against the project's JWKS.
- **Local development:** the API accepts HS256 tokens signed with `AUTH_JWT_SECRET`. Use
  `backend/scripts/mint_dev_token.py` to create them.
- The backend verifies signature, issuer, audience and expiry, then provisions the local
  profile on first request. Clients never send user ids in mutation bodies.

## API (v1)

| Method | Endpoint | Access |
| ------ | -------- | ------ |
| GET / PATCH | `/api/v1/me` | Authenticated |
| GET / POST | `/api/v1/groups` | Authenticated |
| GET / PATCH | `/api/v1/groups/{group_id}` | Member / Admin |
| POST | `/api/v1/groups/{group_id}/archive` | Admin |
| GET | `/api/v1/groups/{group_id}/members` | Member |
| DELETE | `/api/v1/groups/{group_id}/members/{user_id}` | Admin |
| POST | `/api/v1/groups/{group_id}/invitations` | Admin |
| DELETE | `/api/v1/groups/{group_id}/invitations/{invitation_id}` | Admin |
| POST | `/api/v1/invitations/{token}/accept` | Authenticated |

Invite tokens are opaque, single-use, stored only as SHA-256 hashes and expire after 7 days
(configurable up to `INVITATION_MAX_EXPIRY_DAYS`). Non-members receive `404` for group
resources so private groups do not leak their existence. Removing a member deactivates the
membership and keeps the historical row.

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
Postgres or Supabase. Migrations are verified against Postgres through Docker Compose.

## Repository layout

```
backend/     FastAPI app, auth, models, services, tests, Alembic migrations
frontend/    React PWA shell
docs/        Project documentation
.github/     CI workflow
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
| M7 | Telegram assistant: receipts, natural language, confirmation |
| M8 | Production deployment, monitoring, backups |

## Principles

- Money is stored as integer minor units (e.g. cents) with an ISO-4217 currency code — never floating point.
- Every split method is deterministic and covered by tests. The sum of allocations always equals the expense total.
- An LLM may interpret intent, but it is never the calculation authority.
- API and web client share the same application services; clients never write to the database directly.

## License

[MIT](LICENSE)

## Disclaimer

SplitTogether is a personal open-source project. It does not process payments, hold funds, or connect to bank accounts. Settlement records are notes about transfers that happened elsewhere.
