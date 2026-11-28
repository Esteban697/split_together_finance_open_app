# Production architecture

SplitTogether runs as a small, single-region, free-tier deployment on Google Cloud plus
Neon PostgreSQL. There is no always-on database, container, cluster or load balancer.

| Item | Value |
| ---- | ----- |
| Public web app | <https://split-together-app.web.app> |
| API | <https://splittogether-api-481920773593.europe-west1.run.app> |
| GCP project | `split-together-app` (number `481920773593`) |
| Region | `europe-west1` (Belgium) |
| Database | Neon PostgreSQL Free, AWS `eu-central-1` (Frankfurt) |
| Identity | Firebase Authentication (email/password, Google Identity Platform) |
| Hosting | Firebase Hosting, Spark plan, `*.web.app` domain |
| Source | GitHub Actions with Workload Identity Federation |

## Request flow

```
Browser / installed PWA
  |
  |  HTTPS  https://split-together-app.web.app
  v
Firebase Hosting  --/api/** rewrite-->  Cloud Run  splittogether-api  (europe-west1)
  |                                        |
  |  static SPA                            |  pooled PostgreSQL (PgBouncer)
  v                                        v
Firebase Authentication                 Neon PostgreSQL
  |  ID token (RS256)                      (AWS eu-central-1, scale-to-zero)
  v
Cloud Run verifies signature, issuer,
audience, expiry and subject
```

- The SPA is built with the public Firebase web configuration. It is a static bundle; no
  server secrets are present in the frontend.
- Firebase Hosting serves the app and rewrites `/api/**` to the Cloud Run service. The
  service is public because Hosting rewrites need an unauthenticated HTTP endpoint;
  authorization is enforced by the API on every request.
- The API verifies Firebase ID tokens against Google's public certificates. It never trusts
  a user id from a request body. Firebase UIDs map to stable UUID rows in `users.firebase_uid`.
- Database access uses the Neon **pooled** endpoint (`DATABASE_URL`). Alembic migrations use
  the **direct** endpoint (`DATABASE_URL_UNPOOLED`) through the `splittogether-migrate` job.
- The separate Telegram assistant authenticates to `/api/v1/agent/*` with a service token and
  `X-Telegram-User-Id`; it is not deployed from this repository.

## Runtime configuration

Cloud Run service `splittogether-api`:

| Setting | Value |
| ------- | ----- |
| Container port | `8080` |
| CPU / memory | 1 vCPU / 512 MiB |
| Concurrency | 20 requests per instance |
| Minimum instances | 0 (scale to zero) |
| Maximum instances | 3 |
| Request timeout | 300 s |
| Startup CPU boost | enabled |
| Runtime service account | `splittogether-api@split-together-app.iam.gserviceaccount.com` |
| Public access | allowed (required for Hosting rewrite) |

Environment:

| Variable | Source |
| -------- | ------ |
| `APP_ENV=production` | plain environment |
| `AUTH_MODE=firebase` | plain environment |
| `FIREBASE_PROJECT_ID=split-together-app` | plain environment |
| `CORS_ORIGINS` | `https://split-together-app.web.app`, `https://split-together-app.firebaseapp.com` |
| `DATABASE_URL` | Secret Manager `splittogether-database-url:latest` |
| `AGENT_SERVICE_TOKEN` | Secret Manager `splittogether-agent-token:latest` |

Cloud Run job `splittogether-migrate` runs `alembic upgrade head` with the same image and
runtime service account, plus `DATABASE_URL_UNPOOLED` from Secret Manager. The API image
does not run migrations on startup; migrations are an explicit deploy step.

## Security boundaries

- **No service-account JSON keys.** GitHub Actions authenticates through a Workload
  Identity Federation pool restricted to the repository
  `Esteban697/split_together_finance_open_app`, then impersonates
  `splittogether-deployer@split-together-app.iam.gserviceaccount.com`.
- The deployer has only Artifact Registry writer, Cloud Run admin, Firebase Hosting admin,
  service-usage consumer, and `iam.serviceAccountUser` on the runtime account.
- The runtime account can write logs and metrics and read only the secrets it references.
- Secret Manager stores the two Neon URLs and the agent service token. Old secret versions
  are disabled; only the current version is enabled.
- Production startup rejects development JWT/agent secrets, and the API disables
  `/docs`, `/redoc` and `/openapi.json` when `APP_ENV=production`.
- No receipt images or object storage. The app never stores payment credentials.
- Access logs contain request id, method, route template, status and duration only; route
  templates avoid leaking invitation/link tokens from URLs into logs.

## Availability and limits

There is no high-availability guarantee. Both Cloud Run and Neon Free scale to zero and the
Neon Free plan may suspend compute when its monthly quota is exhausted. The first request
after idle is slower because of container start and database resume; a measured cold start
after Neon's five-minute autosuspend was about 760 ms. The deployment is sized for a small
private group, not for a public high-traffic service.

The free-tier guardrails are documented in [cost-analysis.md](cost-analysis.md); operational
procedures are in [operations.md](operations.md).
