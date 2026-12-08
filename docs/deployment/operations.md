# Operations

Operational runbook for the production deployment in
[architecture.md](architecture.md). Keep this file free of secrets and personal data.

## Health and monitoring

| Check | How |
| ----- | --- |
| API liveness | `curl -fsS https://splittogether-api-481920773593.europe-west1.run.app/health` → `{"status":"ok"}` |
| API through Hosting | `curl -fsS https://split-together-app.web.app/api/v1` |
| Web app | `curl -fsS -o /dev/null -w '%{http_code}' https://split-together-app.web.app/` → `200` |
| Cloud Run errors | Cloud Run console → `splittogether-api` → Logs; filter `severity>=ERROR` |
| Latency / 5xx | Cloud Run metrics: request count, request latency, 5xx rate |
| Database | Neon console: compute usage, storage, connections, autosuspend events |
| Spend | Billing → Budgets → **SplitTogether monthly** (€10, alerts 50/80/100%) |

Application access logs are JSON lines with `event=http_request`, `request_id`, `method`,
`route`, `status` and `duration_ms`. Route templates are used instead of raw paths so invite
and link tokens are not written to logs. Every response also carries `X-Request-ID`; use it to
correlate a user report with logs:

```bash
gcloud logging read \
  'resource.type="cloud_run_revision" AND resource.labels.service_name="splittogether-api" AND jsonPayload.request_id="<id>"' \
  --project=split-together-app --limit=50
```

Cloud Run request logs are captured automatically; no uptime-check service is provisioned
because external uptime checks are a paid/monitored resource beyond the €0 target.

AI runs emit a structured `intelligence_run` record with `feature`, `source` (`ai`/`rules`/
`none`), `ai_enabled`, `ai_fallback`, latency and non-sensitive counts. Prompts, expense
descriptions, names, amounts and group content are never logged. Query recent runs with:

```bash
gcloud logging read '"intelligence_run"' --project=split-together-app --freshness=1h --limit=50
```


## Deploying

1. Ensure CI on `main` is green.
2. GitHub → Actions → **Deploy production** → Run workflow.
3. Watch the `production` environment run. It runs tests, builds and pushes the image, runs
   the migration job, deploys Cloud Run, deploys Hosting and smoke-tests the result.
4. For a production-data change, create a Neon manual branch first (see below).

Do not run migrations against production from a laptop. The migration job uses the direct
Neon endpoint with the production service account.

## Database backup and restore

There is no GCS backup bucket. The free-tier recovery controls are:

- **Neon six-hour restore history** (1 GB, Free plan). Any restore target must be within the
  last six hours.
- **Manual Neon branch** before a risky migration. A branch is a copy-on-write snapshot and
  does not consume extra compute while idle.

Before a destructive or data-rewriting migration:

1. Create a Neon branch from the current production branch and record its name.
2. Run the migration job.
3. Validate the app; keep the branch until the next successful deploy.

To recover:

1. Create or restore a Neon branch at the desired timestamp.
2. Copy its pooled and direct connection strings into new Secret Manager versions.
3. Redeploy the API and execute the migration job against the restored branch.
4. Smoke-test sign-in, group read and expense read. Do not assume a branch is production
   until the new revision is serving it.
5. Disable the superseded secret versions.

Restoring loses writes after the restore point. Inform affected users before proceeding.

## Secret rotation

### Neon password

1. Rotate the role password in the Neon console (or with an authorized API call).
2. Add new versions of `splittogether-database-url` and
   `splittogether-database-url-unpooled` from files written without a BOM or trailing CRLF.
3. Force a new Cloud Run revision so instances resolve `latest`:
   `gcloud run services update splittogether-api --region=europe-west1 --update-secrets=DATABASE_URL=splittogether-database-url:latest`
4. Execute the migration job to verify database authentication.
5. Disable the previous secret versions. Keep only one enabled version per secret.

A UTF-8 BOM or CRLF in a secret payload causes SQLAlchemy URL parsing failures. Write payload
files as UTF-8 with no newline; `gcloud secrets versions add --data-file` stores exact bytes.

If a password was changed directly with SQL and the Neon console shows an outdated connection
string, use the console's **Reset password** action to re-sync it, then update both secrets and
redeploy. Prefer the console/API for future rotations.

### Agent service token

1. Generate a new random token in the external assistant project.
2. Add a new Secret Manager version at `splittogether-agent-token` and force a new API
   revision (the API reads `latest` at instance start).
3. Update the assistant’s secret store and deploy it.
4. Disable the old API secret version after the assistant confirms the new token.

## Migration policy

- Migrations run as a Cloud Run job before the new API revision is deployed. The currently
  serving revision may still receive traffic while the job runs, so migrations must be
  backward-compatible (expand/contract, no destructive change in the same deploy).
- Never downgrade production automatically. Prefer a corrective forward migration; use
  Alembic downgrade only with a verified backup branch.
- After changing models, run `uv run alembic revision --autogenerate` and test
  `upgrade → downgrade → upgrade` against Postgres before deploying.

## Rollback

**API:** route traffic to a previous immutable revision:

```bash
gcloud run revisions list --service=splittogether-api --region=europe-west1
gcloud run services update-traffic splittogether-api \
  --region=europe-west1 \
  --to-revisions=<revision-name>=100
```

**Web:** Firebase Hosting console → Release history → roll back to the prior release. The
REST deploy script creates one release per deploy and uploads only changed files.

**Database:** if the bad change is in the schema, restore a Neon branch or apply a corrective
migration. Coordinate API rollback: an older API image may not understand a newly added
non-nullable column, so expand/contract migrations matter.

## Incident checklist

1. Check `/health` and Cloud Run 5xx/latency.
2. If the API is healthy but auth fails, check Firebase authorized domains and the Firebase
   project configuration.
3. If every database request fails, check Neon quota/suspension, then Secret Manager version
   state and connection URLs (without printing them).
4. If the app is down after a deploy, roll back Cloud Run traffic first; inspect migration
   execution status next.
5. Use `X-Request-ID` and the JSON access log to identify the failing route.
6. Record the incident, mitigation and any data loss in the project changelog; do not put
   user content in logs or tickets.

## Free-tier and availability limits

- Cloud Run scales to zero; the first request after idle is slower.
- Neon suspends compute after five minutes idle and may suspend the project when the monthly
  compute or egress quota is exhausted. Storage exhaustion blocks writes.
- Neon Free includes only six hours of restore history and a 1 GB history allowance.
- Firebase Hosting Spark allows 360 MB/day transfer; a heavy asset deploy or a traffic spike
  can exhaust it.
- There is one region and no disaster-recovery replica. A regional GCP or Neon outage is an
  outage for SplitTogether.

If any of these becomes unacceptable, the upgrade path is Neon Launch plus Cloud Run paid
usage, with explicit approval (see [cost-analysis.md](cost-analysis.md)).

## Pre-launch validation record

- Backend: `ruff check`, `ruff format --check`, `mypy`, `pytest` — 157 tests passing.
- Frontend: `npm ci`, `oxlint`, production build with Firebase variables.
- Deployment: GitHub Actions WIF deploy, migration job, Cloud Run and Hosting release all
  succeeded.
- Hosting smoke: root `200`, `/api/v1` responds, unauthenticated `/api/v1/me` is `401`,
  Cloud Run `/health` is `ok`, `/docs` is `404`.
- Browser smoke: real Firebase email/password sign-in through Hosting → Cloud Run → Neon.
- Production agent contract harness: link, context, draft creation, preview reconciliation,
  confirmation, idempotent replay and cancellation passed against production. The disposable
  Firebase user, group, expense, drafts and Telegram link were deleted afterwards.
- Neon cold resume after five-minute autosuspend: about 760 ms.
- Temporary validation users and data are removed after checks.

Remaining operational checks before inviting real users: verify the budget alert email reaches
the billing admin, run one deliberate Neon branch/restore drill, and confirm the external
assistant rotates its copy of the agent token.
