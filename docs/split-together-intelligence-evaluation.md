# SplitTogether Intelligence — evaluation and proposed roadmap

Status: **Slice 1, Slice 2, Slice 3, Group Recap with AI narrative, Slice 4 (group budget,
timeframe and deterministic forecast), budget-aware pulse, Smart Settlement, Smart Alerts v1
and privacy-safe AI observability implemented.** The optional Ollama Cloud path is enabled in
production with validated fallbacks. This document records the original evaluation and the
approved scope.

## 1. Executive recommendation

Build **Group Pulse + Smart Insights first**, as one read-only “Group Intelligence”
snapshot attached to the existing group page. Both are supported by data the app already
stores, require no database migration, and can be implemented deterministically before any
model call is introduced.

AI is a better fit for the next slice: **Expense Intelligence** (category suggestions from a
description, plus duplicate and split-preset suggestions). That is the first place where
semantic interpretation adds value beyond rules. It should still be advisory, behind a
feature flag, and backed by deterministic fallbacks.

Do not build Spending Forecast or Smart Alerts yet. Forecast lacks budgets and a group
timeframe; alerts lack events, preferences and a delivery channel. Both would require new
product data or platform infrastructure before an LLM could help.

## 2. What the repository actually contains

### Stack and deployment

| Concern | Current implementation | Evidence |
| --- | --- | --- |
| Web | React 19 + TypeScript + Vite + Tailwind PWA | `frontend/package.json`, `frontend/src` |
| API | Python 3.13 + FastAPI, SQLAlchemy 2, Alembic | `backend/pyproject.toml`, `backend/app` |
| Auth | Firebase ID tokens in production; dev HS256 locally | `backend/app/auth/`, `frontend/src/auth/` |
| Database | Neon PostgreSQL Free, pooled app URL and direct migration URL | `docs/deployment/architecture.md`, `backend/app/db/session.py` |
| Deployment | Cloud Run `splittogether-api` (0–3 instances, 1 vCPU / 512 MiB, concurrency 20, timeout 300 s), Firebase Hosting, Cloud Run migration job | `docs/deployment/architecture.md`, `.github/workflows/deploy.yml` |
| AI/Ollama | **None present.** No AI SDK, endpoint, prompt, model config, or secret | `backend/pyproject.toml`, `frontend/package.json`, `backend/app/core/config.py` |
| Background work | Only the migration job; no queue, scheduler, worker or notification service | `.github/workflows/deploy.yml`, `docs/deployment/architecture.md` |

The current cost target is €0/month within free tiers with a €10 budget alert
(`docs/deployment/cost-analysis.md`). A paid model endpoint would be a new recurring cost and
must be approved separately.

### Data model relevant to intelligence

`backend/app/models/group.py` (`Group`):

- `id`, `name`, `description`, `currency`, `icon`, `created_by`, `created_at`, `archived_at`.
- **No budget**, **no trip start/end date**, **no category targets**, **no recurring cadence**.
- `GroupMember` stores `role` (`member`/`admin`) and `status` (`invited`/`active`/`removed`).

`backend/app/models/expense.py` (`Expense`, `ExpensePayer`, `ExpenseShare`):

- `description`, `amount_minor`, `currency`, `category`, `expense_date`, `notes`,
  `split_method`, `created_by`, timestamps, soft-delete timestamp.
- Payer and share allocations are immutable snapshot rows; the split method enum is enforced
  in the database.
- Category values are fixed in `backend/app/domain/expenses.py`
  (`food_drink`, `groceries`, `housing`, `transportation`, `travel`, `shopping`,
  `entertainment`, `health`, `utilities`, `other`).

`backend/app/models/settlement.py` (`Settlement`):

- `from_user_id`, `to_user_id`, `amount_minor`, `settlement_date`, `notes`, `created_by`,
  timestamps.

`backend/app/models/preset.py` (`SplitPreset`):

- Group-visible named split configurations. The API exists, but there is no web UI yet; this
  is useful for Expense Intelligence defaults.

`backend/app/models/draft.py` and `backend/app/models/telegram.py` support the external
assistant:

- `ExpenseDraft` stores validated expense payloads and previews; receipts and chat content
  are not stored here.
- The external assistant is a **separate project**; this repository only owns the API
  (`docs/agent-integration.md`).

### Existing deterministic and reusable foundations

- **Expense lifecycle:** `backend/app/services/expenses.py` validates through
  `app.domain.splits`, supports preview without persistence, cursor lists, category/date/text
  filters, payer and participant filters, idempotency, and soft delete.
- **Balances:** `backend/app/services/balances.py:net_balances` computes a signed union of
  payers, shares and settlements; `get_balances` exposes per-member nets and a zero-sum total.
- **Settlement suggestions:** `backend/app/domain/balances.py:simplify_balances` greedily pairs
  debtors and creditors. It is deterministic and advisory, but not proven to minimize the
  number of transfers.
- **Duplicate hints:** `backend/app/services/agent.py:_duplicates` finds expenses with the same
  amount within ±1 day, limited to five candidates. This currently exists only for the agent
  draft flow, not the web expense form.
- **Presets:** `backend/app/api/v1/presets.py`, `backend/app/services/presets.py`; no
  corresponding frontend API methods or UI.
- **Activity:** `frontend/src/pages/ActivityPage.tsx` fetches groups, then the latest eight
  expenses per group and members, combines them client-side and takes the newest 20. It is a
  view, not a persisted event feed.
- **Group page:** `frontend/src/pages/GroupPage.tsx` already shows the member-specific balance
  pill beside the group name and provides Expenses / Balances / Members / Settings tabs.
  `BalancesTab.tsx` already renders suggested transfers and settlement history.
- **Localization:** all UI strings are in `frontend/src/i18n/translations.ts`; any generated
  text must be localized or, preferably, rendered from localized fact templates.

### Tests and quality baseline

- 157 backend tests pass (`uv run pytest`).
- Split and balance math have Hypothesis property tests
  (`backend/tests/test_split_domain.py`, `backend/tests/test_balance_domain.py`).
- Contract tests cover the external assistant and OpenAPI drift
  (`backend/tests/contract/`).
- There is no frontend unit/UI test suite or test script in `frontend/package.json`.
- The deployed production path is Cloud Run + Hosting + Neon, with no AI calls today.

### Facts and assumptions

**Facts verified in the repository:** the stack and deployment configuration above; the
absence of AI/Ollama code and configuration; the group/expense/settlement/preset data model;
the deterministic split and balance services; the existing duplicate and preset foundations;
157 passing backend tests; and the absence of a web notification or event system.

**Assumptions that need confirmation:** groups remain small enough for request-time
aggregation; users want intelligence embedded in the existing group page rather than a new
destination; expense descriptions may be sent to an external model (open question 7); and
Ollama Cloud is acceptable under a new, explicit cost ceiling. These assumptions are not
treated as implementation facts.

## 3. Capability scorecard

Scores are 1–5. For **Implementation effort** and **Risk**, 5 means *better*: very small
effort or low risk. Weighted score uses value 25%, codebase fit 20%, effort 15%, data
readiness 15%, AI suitability 10%, operational simplicity 10%, risk 5%. The raw scores are
shown so a high total cannot hide a weak dimension.

| Capability | Value | Fit | Effort | Size | Data | AI fit | Ops | Risk | Weighted | Verdict |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Group Pulse | 4 | 4 | 4 | S–M | 3 | 2 | 4 | 5 | **3.70** | Build first, simplified |
| Smart Insights | 4 | 5 | 4 | M | 4 | 3 | 3 | 4 | **4.00** | Build first |
| Spending Forecast | 3 | 2 | 2 | L–XL | 2 | 2 | 3 | 3 | **2.40** | Defer until budgets/timeframe |
| Smart Settlement | 3 | 4 | 4 | M | 5 | 1 | 5 | 5 | **3.75** | Deterministic enhancement, not AI |
| Expense Intelligence | 4 | 4 | 3 | M | 4 | 5 | 2 | 4 | **3.75** | Best first AI slice |
| Smart Alerts | 3 | 1 | 1 | L–XL | 2 | 3 | 2 | 3 | **2.05** | Defer; needs a notification platform |
| Group Recap | 3 | 4 | 4 | S–M | 4 | 3 | 3 | 5 | **3.60** | Follow-on to Insights |

The scores favor **Group Pulse + Smart Insights** as the first release, with **Expense
Intelligence** as the first genuinely generative feature after that.

## 4. Capability assessment

### 4.1 Group Pulse — build first, simplified

**What the app can support today:** archived, settled, active, quiet, and open-balance states
from group membership, expense dates, settlement dates, current balances and archive status.
The existing balance pill on `GroupPage.tsx` is already a small user-specific pulse.

**What it cannot support without new product data:** “on track”, “spending faster” and
“needs attention” imply a budget, category target or trip timeframe. `Group` has none of
these. “Trip completed” is only represented by `archived_at`; there is no trip end date.

**Recommendation:** MVP states should be `archived`, `settled`, `active`, `quiet`, and
`open_balance`. Add “needs attention” only after the product defines thresholds. Do not use
an LLM to invent a status; deterministic rules are sufficient. The LLM may later phrase a
one-sentence recap, but it must not decide whether a group is healthy.

**Evidence:** `backend/app/models/group.py`, `backend/app/services/balances.py`,
`frontend/src/pages/GroupPage.tsx`, `frontend/src/pages/ActivityPage.tsx`.

**Effort:** S–M, no migration. **Risk:** misleading status if thresholds are arbitrary.

### 4.2 Smart Insights — build first

**Available data:** total spend, expense count, category totals, per-member paid and share
amounts, expense frequency, largest expenses, last activity, and settlement progress. All
are derived from existing tables; no new persistence is required.

**Useful first insights:**

- Category mix (“Food & drink is 58% of spend this month”).
- Top contributor / top spender, using deterministic paid/share totals.
- Largest expense or most frequent category.
- Activity change vs the previous comparable period, when enough history exists.
- Open balance / settlement progress.

**AI fit:** moderate. An LLM can rank and phrase insights, but the app is bilingual and all
financial values must remain deterministic. Recommended contract: server calculates facts
and returns fact IDs/values; the frontend renders localized templates. If an LLM writes
narrative, it receives only the validated facts and must not emit monetary arithmetic.

**Evidence:** `backend/app/models/expense.py`, `backend/app/services/expenses.py`,
`backend/app/services/balances.py`, `frontend/src/i18n/translations.ts`.

**Effort:** M, no migration. **Risk:** sparse groups (0–1 expenses) and misleading period
comparisons; require fallbacks.

### 4.3 Spending Forecast — defer

**Blocking facts:** no group budget, no trip start/end date, no category target, no recurring
commitment, and no historical cross-group baseline. `created_at` and `expense_date` permit a
run-rate, but “likely final group spend” has no defined horizon. An LLM cannot fix missing
time and target data.

**Prerequisite slice:** decide and persist a budget and/or group timeframe, then implement a
deterministic baseline (spend to date / elapsed days × remaining days) with uncertainty and
fallback. AI wording is optional; AI arithmetic is prohibited.

**Effort:** L–XL including schema, API, UI, tests, and product decisions. **Decision:** defer
until budgets are explicitly approved.

### 4.4 Smart Settlement — deterministic enhancement, not AI

The current greedy algorithm already nets balances and produces understandable suggestions.
It is not guaranteed to minimize the number of transfers, but the group sizes here are small.
Possible improvements are deterministic:

- Compare greedy output with an exact/DP optimizer for small member counts.
- Add a localized explanation of the current plan and why it is suggested.
- Show transfer count and outstanding total.

An LLM must not calculate or reorder settlement amounts. If explanation is added, use
templates from validated balances. **Evidence:** `backend/app/domain/balances.py`,
`backend/app/services/balances.py`, `frontend/src/pages/group/BalancesTab.tsx`.

**Effort:** M. **Decision:** not part of V1; consider a deterministic V2 enhancement.

### 4.5 Expense Intelligence — best first AI slice

**Existing foundations:** the expense form already has description, category, amount, payer,
split methods and live server-side preview. The backend has duplicate detection for agent
drafts and a presets API. The web form does not show duplicate hints or presets yet.

**Recommended scope, in order:**

1. **Deterministic duplicate warning** in the web form using the same amount/date rule as
   `_duplicates`.
2. **Deterministic preset/default-split suggestion** from existing group presets.
3. **LLM category suggestion and optional description cleanup** from the description, with a
   strict category enum and confidence threshold.
4. User must confirm; never auto-apply or auto-save. The preview endpoint remains the
   calculation authority.

**Privacy:** send only the description, locale and category/preset vocabulary to the model.
Do not send notes, amounts, member emails, Telegram IDs or receipt images.

**Latency/cost:** call once on explicit “Suggest” or on description blur, debounced; never per
keystroke. Timeout around 3 seconds; fall back to deterministic keyword rules or no suggestion.
**Evidence:** `frontend/src/pages/ExpenseFormPage.tsx`, `backend/app/services/agent.py`,
`backend/app/api/v1/presets.py`, `backend/app/services/expenses.py`.

**Effort:** M, no migration. **Risk:** privacy of descriptions and model latency; both are
manageable with minimization and fallback.

### 4.6 Smart Alerts — defer

**Blocking facts:** no notification model, no read/unread state, no last-seen state, no email
or push delivery outside Firebase authentication emails, no event stream and no scheduler.
`ActivityPage.tsx` is a client-side aggregation fetched on demand. Building alerts means
building an event/read model, preferences, deduplication, delivery, and probably a scheduler
or queue — L–XL, disproportionate to the current free-tier design.

**Recommendation:** do not build a notification platform for the MVP. A “needs attention”
statement inside the Group Pulse card is the safe subset. Revisit after Pulse/Insights show
that users act on in-app intelligence.

### 4.7 Group Recap — follow-on to Insights

A recap can reuse the same aggregates as Smart Insights: group name, date range, total spend,
category mix, members, settlement state, archived status. It can be live or shown when a group
is archived. No persistence is required for a read-only recap. Deterministic fact templates
are preferred; an LLM can optionally convert facts to prose, in the user’s language, without
numbers.

**Effort:** S–M once the aggregate service exists. **Decision:** V2, bundled with the
Insights fact model rather than a separate subsystem.

## 5. Recommended scope and release sequence

### Build now — V1 “Group Intelligence basics”

One read-only intelligence snapshot on the existing group page:

- **Group Pulse:** archived / settled / active / quiet / open balance.
- **Smart Insights:** 2–3 deterministic, localized facts (category mix, top contributor or
  largest expense, activity change when enough history exists).
- Optional “recap” sentence built from the same facts.

No database migration, no new deployment resource, no model call required. This creates
visible value and validates whether users engage with intelligence before adding AI cost.

### Build next — V1.1 “Expense Intelligence”

- Duplicate warning and preset/default-split suggestions first (deterministic).
- LLM category suggestion with confidence, explicit user confirmation and deterministic
  fallback.
- Feature flag and per-environment configuration; no automatic changes.

### Defer — V2 “Better decisions”

- Group Recap with optional narrative.
- Deterministic settlement explanation/optimizer.
- Spending Forecast only after budgets and a group timeframe are approved and persisted.

### Do not build yet — V3 “Proactive experience”

- Smart Alerts and any push/email notification platform.
- Chat, conversational agent or AI destination inside the web app.
- LLM balance calculations, settlement calculations, automatic expense edits or transfers.
- Receipt OCR/vision in this repository (the external assistant is the right boundary).

## 6. Proposed architecture

```
React GroupPage
  └─ GET /api/v1/groups/{id}/intelligence
       └─ app/services/intelligence.py (read-only aggregates)
            ├─ Group / GroupMember
            ├─ Expense / ExpensePayer / ExpenseShare
            ├─ Settlement
            └─ SplitPreset (preset names only)
```

- Add `backend/app/schemas/intelligence.py` for `GroupIntelligenceRead`,
  `GroupPulseRead`, `InsightRead` and `IntelligenceFactRead`.
- Add `backend/app/services/intelligence.py`; use SQL aggregates and the existing
  `require_membership` and `net_balances` conventions. Do not load full expense histories.
- Add `backend/app/api/v1/intelligence.py` and include it in `backend/app/api/v1/router.py`.
- Add frontend types/API method and a `GroupIntelligenceCard` rendered on
  `frontend/src/pages/GroupPage.tsx`, above the tabs. Provide the existing balance pill and a
  skeleton/fallback while loading.
- Add translation keys under `intelligence.*` in `frontend/src/i18n/translations.ts`.
- No Redis, vector database, queue, separate service, or schema change for V1.

### Optional AI boundary for V1.1

- Add a small provider interface (for example `intelligence_provider.py`) with a cloud
  Ollama implementation and a deterministic fallback.
- Validate every response with Pydantic, cap output length, allow only the category enum and
  confidence; reject unknown categories.
- Configure via environment and Secret Manager: base URL, API key, model name, timeout and
  feature flag. Do not commit credentials or prompts containing user data to logs.
- Call the model at most once per form session for expense suggestions; cache or debounce.
  Do not call on every keystroke or every list render.
- The model may classify and write non-financial wording. It must not compute balances,
  debts, split amounts, settlement amounts or currency conversions.

## 7. Data and prompt contracts

### 7.1 Group Intelligence — deterministic response

```json
{
  "group_id": "uuid",
  "currency": "EUR",
  "generated_at": "2026-12-08T12:00:00Z",
  "pulse": {
    "state": "open_balance",
    "facts": {
      "expense_count": 12,
      "total_spend_minor": 24500,
      "last_activity": "2026-12-06",
      "settled": false
    }
  },
  "insights": [
    {
      "kind": "category_mix",
      "params": { "category": "food_drink", "percent": 58 },
      "severity": "info"
    },
    {
      "kind": "largest_expense",
      "params": { "description": "Dinner", "amount_minor": 8600 },
      "severity": "info"
    }
  ]
}
```

The frontend translates `kind` and formats all amounts with the active locale. No numbers are
recalculated in the client.

### 7.2 Optional LLM narrative — constrained output

Input contains only validated facts, locale and approved fact IDs. Output is a short
qualitative narrative and an ordering of facts. Prefer refusing numeric tokens from the model
and letting the server/frontend insert localized quantities.

```json
{
  "summary": "Most spending went to food and drink, and the group still has an open balance.",
  "insight_order": ["category_mix", "open_balance"],
  "tone": "concise"
}
```

Validation rules: max 3 insights, max 240 characters, allowed fact IDs only, no HTML, no
financial arithmetic, and fallback to deterministic templates on any invalid output.

### 7.3 Expense Intelligence suggestion

```json
{
  "category": "food_drink",
  "confidence": 0.91,
  "normalized_description": "Dinner",
  "suggested_preset_name": "Couples 50/50",
  "duplicate_expense_ids": ["uuid"]
}
```

Only `category`, `confidence` and optional non-financial description may come from the model;
duplicates and preset suggestions are deterministic. The user explicitly applies suggestions;
the existing preview endpoint remains authoritative.

## 8. Cost, latency and operations

| Item | Assessment |
| --- | --- |
| V1 deterministic snapshot | No model calls; one aggregate query per group open; expect well under 300 ms for small groups; no new infrastructure |
| Expense suggestions | At most one model call per form session, debounced/on demand; target p95 under 3 s; fallback to rules if slower or unavailable |
| Insight narrative | Optional, cache per group version for 5–10 minutes if enabled; never on every render |
| Model pricing | **Not verified.** Ollama Cloud pricing, model limits, data-processing terms and free allowance must be confirmed before coding |
| Current spend target | €0/month with a €10 alert; any paid model usage needs an explicit cost cap and approval |
| Availability | All deterministic features work without the model; AI must be an enhancement, never a dependency |
| Privacy | Send only the minimum facts/description; never emails, Telegram IDs, receipts, notes or full histories; log status/latency, not prompts |
| Scaling | Cloud Run 0–3 instances, 512 MiB, 300 s timeout; no queue or shared cache; do not add a separate AI service for V1 |

## 9. Implementation slices

### Slice 1 — deterministic Group Intelligence (smallest next change)

Affected files:

- `backend/app/schemas/intelligence.py` (new)
- `backend/app/services/intelligence.py` (new)
- `backend/app/api/v1/intelligence.py` (new)
- `backend/app/api/v1/router.py`
- `backend/tests/test_intelligence.py` (new)
- `frontend/src/lib/types.ts`
- `frontend/src/lib/api.ts`
- `frontend/src/components/GroupIntelligenceCard.tsx` (new)
- `frontend/src/pages/GroupPage.tsx`
- `frontend/src/i18n/translations.ts`
- `docs/openapi.json` and `docs/agent-integration.md` only if the API contract changes
  (this endpoint is web-only; agent contract need not change)

Acceptance criteria:

- Only active group members can read the snapshot; non-members get `404 GROUP_NOT_FOUND`.
- Empty group, one-expense group, archived group, settled group and mixed-category group are
  covered by tests.
- All money comes from integer minor-unit aggregates; no frontend or model arithmetic.
- Every label is localized in English and Latin American Spanish.
- The group page remains usable if the intelligence request fails.
- No migration, no new dependency, no model call.

### Slice 2 — Expense Intelligence (requires approval of model usage)

Affected files:

- `backend/app/schemas/intelligence.py` or `suggestions.py`
- `backend/app/services/intelligence_provider.py` (new provider boundary)
- `backend/app/services/expenses.py` (reuse duplicate rule; no financial changes)
- `backend/app/api/v1/expenses.py` or a new suggestions route
- `backend/app/core/config.py` (flags/timeouts/model config)
- `backend/tests/test_expense_suggestions.py`
- `frontend/src/pages/ExpenseFormPage.tsx`
- `frontend/src/lib/api.ts`, `frontend/src/lib/types.ts`, translations
- Secret Manager/environment and deployment docs for the AI endpoint

Acceptance criteria:

- User must confirm every suggestion; nothing is auto-saved or auto-edited.
- Unknown categories and malformed model output are rejected; fallback is silent.
- A model timeout does not block preview, save, balances or settlement.
- No prompt payloads or user identifiers in logs.
- A monthly call/cost cap is configured before enabling the feature.

### Slice 3 — later, only after evidence

- Group Recap: reuse the same fact model; no new data source.
- Deterministic settlement optimizer/explanation: property tests comparing transfer count.
- Spending Forecast: first add and approve budget/timeframe data; then baseline calculation,
  with optional language-only AI.
- Smart Alerts: only after event/read state, preferences and delivery are explicitly scoped.

## 10. Explicit financial-correctness boundary

The following remain deterministic backend responsibilities, with tests and no LLM authority:

- Expense amount validation and all split methods.
- Payer/share snapshots and remainder distribution.
- Net balances and settlement direction.
- Settlement suggestions and any future optimized plan.
- Currency and minor-unit arithmetic.
- Expense creation, updates, deletion and draft confirmation.

An LLM may classify, summarize, order facts and draft wording. It may not create or alter
amounts, balances, debts, splits, settlements or currency conversions. Suggestions are
advisory and require user confirmation.

## 11. Open questions

Only these need product/infrastructure answers; the repository cannot answer them:

1. What exactly should “on track”, “spending faster” and “needs attention” mean? Do groups
   get budgets, category targets, or trip start/end dates?
2. What Ollama Cloud plan/model/credentials are available, what are the pricing/rate limits,
   and what data-processing terms apply?
3. What monthly AI cost ceiling is acceptable given the current €0 target and €10 alert?
4. Should generated intelligence appear in English, Latin American Spanish, or the viewer’s
   current locale? Recommend the viewer’s locale.
5. Is a group recap visible to all members or admins only? Default recommendation: all active
   members, since balances and expenses are already visible to them.
6. If Smart Alerts are eventually desired, which channels and preferences are in scope
   (in-app only, email, push, Telegram)?
7. May expense descriptions leave the application for classification? If not, Expense
   Intelligence must remain deterministic.

## 12. Final recommendation

**Best first release:** a deterministic, localized **Group Intelligence card** on the group
page combining **Group Pulse** and **Smart Insights**, built from existing group, expense and
settlement data. It gives immediate visible value, avoids model cost and financial risk, and
creates the fact model that later AI and recap features reuse.

**Explicitly not yet:** Spending Forecast, Smart Alerts, chat, autonomous financial actions,
LLM settlement/balance math, vector databases, notification infrastructure or a separate AI
service.

**Smallest next implementation slice:** `GET /api/v1/groups/{group_id}/intelligence` with a
read-only aggregate service and Pydantic response schema, covered by empty/archived/non-member
tests; then render a localized card on `frontend/src/pages/GroupPage.tsx`. No migration, no AI
provider, no new infrastructure.

**Main risks and acceptance criteria:** misleading pulse states (use only data-supported
states and explicit thresholds), privacy of any future model input (minimize and document),
latency/cost (cache, debounce, timeout, fallback), and financial drift (server-only
deterministic math). The Slice 1 acceptance criteria above are the gate before any model call
is enabled.
