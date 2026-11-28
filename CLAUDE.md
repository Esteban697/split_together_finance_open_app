# CLAUDE.md — SplitTogether

Guidance for Claude Code when working in this repository. Read it before every task.

## Project

SplitTogether is a self-hosted, mobile-first shared-expense app (PWA + JSON API) for small private groups. It records expenses, computes deterministic balances and suggests settlements. It never processes payments.

The canonical product/technical specification lives **locally only** as `SplitTogether_Product_Technical_Specification.html` (gitignored). This repository is public: do not commit, quote or derive personal data from it.

## Repository layout

```
backend/   FastAPI app (app/), tests/, Alembic migrations
frontend/  React + TypeScript + Vite + Tailwind PWA
docs/      Public documentation
.github/   CI workflows
```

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
| Migration | `uv run alembic revision --autogenerate -m "..."` then `uv run alembic upgrade head` |

Frontend (run inside `frontend/`):

| Task | Command |
| ---- | ------- |
| Install deps | `npm ci` (or `npm install` when changing deps) |
| Dev server | `npm run dev` |
| Lint | `npm run lint` |
| Build | `npm run build` |

Full stack: `docker compose up --build` (web on :8080, API on :8000).

## Non-negotiable domain rules

- Money is integer minor units plus an ISO-4217 currency code. Never binary floating point.
- Every split method is deterministic, lives in a framework-independent domain service, and is covered by unit/property tests.
- Sum of allocations always equals the expense amount; remainder distribution is stable and documented.
- Persisted allocations are immutable snapshots taken at save time.
- Group net balances always sum to zero; no implicit FX conversion.
- An LLM may interpret intent but must never be the calculation authority. Agent endpoints commit server-validated drafts.
- API and web client call the same application services; clients never write to the database directly.

## Public repository hygiene

- Never commit `.env`, credentials, tokens, Supabase service keys, Telegram IDs/chat content or receipt images with personal data.
- Keep `.env.example` limited to placeholder values.
- Test fixtures use `example.com` emails and generic names (Alex, Sam, Jordan). No real people, amounts or receipts.
- Do not log tokens, receipt payloads or chat content. Request IDs are fine.

## Workflow

- Implement one milestone at a time (M0–M8, see README). Do not jump ahead.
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
