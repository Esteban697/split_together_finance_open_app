# Deployment guide

This is the reproducible setup for the production deployment described in
[architecture.md](architecture.md). The live project already exists; this guide is for a
rebuild, disaster recovery, or a fork.

> Never commit database URLs, service tokens, Firebase private keys or `.env` files. Commands
> below read secrets from files or Secret Manager and never print them.

## 1. Prerequisites

- A Google Cloud project with billing enabled (project `split-together-app` is used here).
- A [Neon](https://neon.com) account on the Free plan.
- A Firebase project. In this deployment Firebase is linked to the same GCP project.
- A GitHub repository with Actions enabled.
- Local tools: `gcloud`, `gh`, Python 3.13, Node 26 and `uv` (or use the CI workflow).

The deployment uses `europe-west1`. Neon uses AWS `eu-central-1` (Frankfurt), the closest
free-plan region.

## 2. Enable Google Cloud APIs

```bash
PROJECT_ID=split-together-app
gcloud config set project "$PROJECT_ID"
gcloud services enable \
  run.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com \
  sts.googleapis.com \
  cloudresourcemanager.googleapis.com \
  serviceusage.googleapis.com \
  logging.googleapis.com \
  monitoring.googleapis.com \
  billingbudgets.googleapis.com \
  firebase.googleapis.com \
  firebasehosting.googleapis.com \
  identitytoolkit.googleapis.com
```

Initial API enablement can take a few minutes to propagate; retry a `PERMISSION_DENIED`
caused by a just-created project or API.

## 3. Neon PostgreSQL

1. Create a Neon project in AWS `eu-central-1` with database `neondb`.
2. Copy both connection strings:
   - **pooled** (host contains `-pooler`) → `DATABASE_URL`
   - **direct** → `DATABASE_URL_UNPOOLED`
3. Keep `sslmode=require`. The API uses the pooled endpoint with a small SQLAlchemy pool;
   Alembic uses the direct endpoint.
4. Store both in Secret Manager (see step 5). Do not put them in the repository.
5. Record the Neon Free limits: 100 CU-hours and 5 GB egress per project per month, 1 GB
   storage, five-minute autosuspend and six-hour restore history. See
   [cost-analysis.md](cost-analysis.md).

Apply migrations with the migration job after the first image exists (step 7). Neon's first
query after idle resumes compute; expect a sub-second penalty.

## 4. Firebase Authentication and Hosting

1. Add Firebase to the GCP project and create a **Web app** (the web config values are public).
2. Enable **Email/Password** under Authentication → Sign-in method. If the project has not
   initialized Identity Platform, initialize it first (`identityPlatform:initializeAuth`).
3. Add authorized domains: `split-together-app.firebaseapp.com`,
   `split-together-app.web.app` and `localhost` for local development.
4. Deploy the SPA to Firebase Hosting. The repository uses the REST-based
   [`infra/deploy_hosting.py`](../../infra/deploy_hosting.py) rather than the Firebase CLI, so
   the GitHub Actions access token can deploy without an interactive login. The Hosting
   config rewrites `/api/**` to the `splittogether-api` Cloud Run service in `europe-west1`
   and sends all other paths to `/index.html`.
5. The site is served on the free `https://split-together-app.web.app` domain. No custom
   domain is configured.

Frontend build-time variables (all public):

```text
VITE_FIREBASE_API_KEY
VITE_FIREBASE_AUTH_DOMAIN
VITE_FIREBASE_PROJECT_ID
VITE_FIREBASE_APP_ID
```

The production build never falls back to development tokens. If these values are missing,
the app shows a configuration error instead of a dev-token form.

## 5. Service accounts, secrets and registry

Create the runtime and deployer service accounts:

```bash
gcloud iam service-accounts create splittogether-api --display-name "SplitTogether runtime"
gcloud iam service-accounts create splittogether-deployer --display-name "SplitTogether deployer"
```

Runtime account roles:

- `roles/logging.logWriter`
- `roles/monitoring.metricWriter`
- secret access on `splittogether-database-url`, `splittogether-database-url-unpooled` and
  `splittogether-agent-token`

Deployer account roles:

- `roles/artifactregistry.writer`
- `roles/run.admin`
- `roles/firebasehosting.admin`
- `roles/serviceusage.serviceUsageConsumer`
- `roles/iam.serviceAccountUser` on the runtime account only

Create secrets from files so whitespace and byte-order marks do not corrupt the values:

```bash
gcloud secrets create splittogether-database-url --replication-policy=automatic
gcloud secrets versions add splittogether-database-url --data-file=/secure/pooled-url.txt

gcloud secrets create splittogether-database-url-unpooled --replication-policy=automatic
gcloud secrets versions add splittogether-database-url-unpooled --data-file=/secure/direct-url.txt

gcloud secrets create splittogether-agent-token --replication-policy=automatic
python -c 'import secrets; print(secrets.token_urlsafe(48))' > /secure/agent-token.txt
gcloud secrets versions add splittogether-agent-token --data-file=/secure/agent-token.txt
```

The production agent token must not be the development placeholder from `.env.example`.
Store the token in the external assistant's own secret store after creation.

Create the Artifact Registry repository and apply the cleanup policy:

```bash
gcloud artifacts repositories create splittogether \
  --repository-format=docker \
  --location=europe-west1 \
  --description "SplitTogether API images"

gcloud artifacts repositories set-cleanup-policies splittogether \
  --location=europe-west1 \
  --policy=infra/artifact-cleanup-policy.json \
  --no-dry-run
```

## 6. Cloud Run service and migration job

Build the first image after the backend checks pass:

```bash
IMAGE=europe-west1-docker.pkg.dev/split-together-app/splittogether/api:initial
gcloud auth configure-docker europe-west1-docker.pkg.dev
docker build -t "$IMAGE" backend
docker push "$IMAGE"
```

Create the migration job. It runs Alembic against the direct Neon endpoint. The API
container's default command is only `uvicorn`; migrations are never implicit at runtime.

```bash
gcloud run jobs create splittogether-migrate \
  --region=europe-west1 \
  --image="$IMAGE" \
  --command=alembic \
  --args=upgrade,head \
  --service-account=splittogether-api@split-together-app.iam.gserviceaccount.com \
  --set-env-vars=APP_ENV=production,AUTH_MODE=firebase,FIREBASE_PROJECT_ID=split-together-app \
  --set-secrets=DATABASE_URL=splittogether-database-url:latest,DATABASE_URL_UNPOOLED=splittogether-database-url-unpooled:latest,AGENT_SERVICE_TOKEN=splittogether-agent-token:latest \
  --max-retries=1 \
  --task-timeout=10m
```

Create the API service (or update the existing one). Cloud Run must allow unauthenticated
invocations because Firebase Hosting rewrites cannot attach an identity token; the app still
requires a valid Firebase ID token for API access.

The `CORS_ORIGINS` value is a JSON array containing commas, so put the environment in a file
rather than passing it through the comma-separated `--set-env-vars` flag:

```yaml
# /secure/prod-env.yaml (never commit this file)
APP_ENV: production
AUTH_MODE: firebase
FIREBASE_PROJECT_ID: split-together-app
CORS_ORIGINS: '["https://split-together-app.web.app","https://split-together-app.firebaseapp.com"]'
```

```bash
gcloud run deploy splittogether-api \
  --region=europe-west1 \
  --image="$IMAGE" \
  --service-account=splittogether-api@split-together-app.iam.gserviceaccount.com \
  --allow-unauthenticated \
  --port=8080 \
  --cpu=1 \
  --memory=512Mi \
  --concurrency=20 \
  --min-instances=0 \
  --max-instances=3 \
  --timeout=300 \
  --env-vars-file=/secure/prod-env.yaml \
  --set-secrets=DATABASE_URL=splittogether-database-url:latest,AGENT_SERVICE_TOKEN=splittogether-agent-token:latest
```

Then run the migration job once:

```bash
gcloud run jobs execute splittogether-migrate --region=europe-west1 --wait
```

## 7. GitHub Actions with Workload Identity Federation

Create a Workload Identity pool and an OIDC provider restricted to this repository, then
grant the repository principal `roles/iam.workloadIdentityUser` on the deployer service
account. No service-account key is downloaded or stored.

Set repository variables (Settings → Secrets and variables → Actions → Variables):

| Variable | Purpose |
| -------- | ------- |
| `GCP_PROJECT_ID` | `split-together-app` |
| `GCP_REGION` | `europe-west1` |
| `GCP_WORKLOAD_IDENTITY_PROVIDER` | Full provider resource name |
| `GCP_DEPLOYER_SERVICE_ACCOUNT` | Deployer service-account email |
| `VITE_FIREBASE_API_KEY` | Firebase web API key (public) |
| `VITE_FIREBASE_AUTH_DOMAIN` | `split-together-app.firebaseapp.com` |
| `VITE_FIREBASE_PROJECT_ID` | `split-together-app` |
| `VITE_FIREBASE_APP_ID` | Firebase web app id (public) |

The **Deploy production** workflow (`.github/workflows/deploy.yml`) is manual
(`workflow_dispatch`) and runs with the `production` GitHub environment. It:

1. runs a separate `checks` job with no OIDC token: backend lint, format, type checks and
   tests; frontend dependency install, lint and build with the Firebase variables; uploads
   the built `frontend/dist` as an artifact;
2. starts the `deploy` job only after checks pass, downloads that artifact, and then
   authenticates through WIF to obtain a short-lived access token;
3. builds and pushes the API image tagged with the commit SHA;
4. updates and executes `splittogether-migrate`, waiting for success;
5. deploys the API image to Cloud Run;
6. deploys the already-built `frontend/dist` with `infra/deploy_hosting.py`;
7. smoke-tests the Hosting root, the API root, unauthenticated `401`, Cloud Run `/health`
   and the production-only `404` for `/docs`.

Dependency installs and builds run only in the token-less `checks` job. Keep it that way:
the deploy job must not run `uv sync`, `npm ci` or other dependency lifecycle scripts
after GitHub exposes the job-scoped OIDC token.

Migrations run before the new API revision receives traffic. Keep migrations
backward-compatible with the currently serving revision.

## 8. Verification

```bash
curl -fsS https://split-together-app.web.app/
curl -fsS https://split-together-app.web.app/api/v1
curl -s -o /dev/null -w '%{http_code}\n' https://split-together-app.web.app/api/v1/me   # 401
curl -fsS https://splittogether-api-481920773593.europe-west1.run.app/health
curl -s -o /dev/null -w '%{http_code}\n' https://splittogether-api-481920773593.europe-west1.run.app/docs  # 404
```

Also sign in through the web app with a real Firebase user, create a group and expense, and
confirm balances. See [operations.md](operations.md) for the full validation checklist.

## 9. Optional expense-intelligence model

Expense suggestions work without a model: category rules, duplicate warnings and split-preset
suggestions are deterministic. Group recaps also remain fully usable without a model. Ollama
Cloud is optional and disabled by default. It may classify an expense description into the
existing category enum or write a short qualitative recap from validated facts; it never
calculates amounts, splits, balances or settlements.

Before enabling it, verify the Ollama Cloud plan, model availability, pricing, rate limits and
data-processing terms. Do not enable it under the current €0 target without an explicit cost
ceiling.

```bash
# Store the key without echoing it.
gcloud secrets create splittogether-ollama-api-key --replication-policy=automatic
gcloud secrets versions add splittogether-ollama-api-key --data-file=/secure/ollama-key.txt
gcloud secrets add-iam-policy-binding splittogether-ollama-api-key \
  --member=serviceAccount:splittogether-api@split-together-app.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor

# Enable the model on the API service.
gcloud run services update splittogether-api \
  --region=europe-west1 \
  --update-env-vars=INTELLIGENCE_LLM_ENABLED=true,OLLAMA_MODEL=<model>,OLLAMA_BASE_URL=https://ollama.com \
  --update-secrets=OLLAMA_API_KEY=splittogether-ollama-api-key:latest
```

`OLLAMA_TIMEOUT_SECONDS` defaults to 3 seconds. Any timeout, malformed response or unavailable
provider falls back to category rules and never blocks expense entry. Set
`INTELLIGENCE_LLM_ENABLED=false` to return to deterministic-only behavior.

`AI_DAILY_CALL_LIMIT` defaults to 100 paid model calls per user per feature per UTC
day. The quota is stored in PostgreSQL (`ai_usage_daily`) so it is shared by every
Cloud Run instance. When it is exhausted, expense suggestions fall back to keyword
rules and the recap omits the AI narrative; deterministic features continue to work.

`DAILY_WRITE_LIMIT` defaults to 200 storage-growing writes per user per UTC day
(groups, expenses, drafts, invitations, presets and settlements). The counter lives in
`write_usage_daily` and returns `429 WRITE_QUOTA_EXCEEDED` when exhausted, protecting
the free-tier database from a single account.

`AI_MINUTE_CALL_LIMIT` (default 5) and `WRITE_MINUTE_LIMIT` (default 20) add a shared
per-user minute-window burst limit using `rate_limit_minutes`. AI burst limits fall back
to deterministic behavior; write burst limits return `429 WRITE_RATE_LIMITED`.

## 10. Local development after cloning

```bash
cp .env.example backend/.env       # edit for local values
docker compose up --build          # web :8080, API :8000, Postgres :5432
```

For a Neon-backed development instance, set both `DATABASE_URL` (pooled) and
`DATABASE_URL_UNPOOLED` (direct) in `backend/.env`; never commit that file.

## Rollback

- **API:** Cloud Run revisions are immutable. Move traffic back to the previous revision:

  ```bash
  gcloud run services update-traffic splittogether-api \
    --region=europe-west1 \
    --to-revisions=<previous-revision>=100
  ```

- **Web:** use the Firebase Hosting console's release history to roll back to a previous
  release, or redeploy a known-good `frontend/dist`.
- **Database:** a migration rollback is a separate, deliberate operation. Prefer a
  corrective forward migration. Neon's restore window is six hours; see
  [operations.md](operations.md).
