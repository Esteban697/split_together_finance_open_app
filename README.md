# SplitTogether

[![CI](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml/badge.svg)](https://github.com/Esteban697/split_together_finance_open_app/actions/workflows/ci.yml)

A self-hosted, mobile-first shared-expense app for trips, households, couples and friend groups — with flexible splitting, deterministic balances and **no payment processing**.

> **Status: M0 — repo foundation.** The API and web shell run locally; features land milestone by milestone (see [Roadmap](#roadmap)).

## Why

SplitTogether replaces the daily-use essentials of Splitwise for a small circle of friends and family, without artificial free-tier limits or in-app payments. It records expenses, computes who owes whom and keeps an honest history. Money moves outside the app; SplitTogether only records that it happened.

## Features (target)

- Groups, members, invitations and roles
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

The compose file uses **development-only** database credentials. Never reuse them anywhere real.

## Local development (without Docker)

Backend:

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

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

## Repository layout

```
backend/     FastAPI app, domain services, tests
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
