# Cost analysis

The deployment target is **€0 per month** for a small private group. The design deliberately
avoids every always-on paid component: no Cloud SQL, Cloud NAT, load balancer, Kubernetes,
Redis, GCS bucket or minimum Cloud Run instance.

Prices and free-tier allowances change. The figures below reflect the services as evaluated
in November 2026; verify the linked pricing pages before making commitments.

## Component costs

| Component | Billing model | Expected usage | Expected cost |
| --------- | ------------- | -------------- | ------------- |
| Firebase Hosting (Spark) | 10 GB stored, 360 MB/day transfer | One small SPA | €0 |
| Firebase Authentication | Email/password; no charge for a small user base | A handful of users | €0 |
| Cloud Run `splittogether-api` | Always-free monthly allowance, then per request/CPU/memory | Low, bursty traffic; scales to zero | €0 |
| Cloud Run job `splittogether-migrate` | Same Cloud Run compute pricing | One short execution per deploy | €0 |
| Artifact Registry | 0.5 GB free, then storage per GB-month | About 207 MB at hand-off; cleanup policy keeps 5 versions | €0 |
| Secret Manager | 6 active versions and 10,000 access operations free | 3 active versions, few reads | €0 |
| Cloud Logging / Monitoring | 50 GiB logs and basic metrics free | Request logs only | €0 |
| Cloud Build | Not used | Image builds run on GitHub Actions | €0 |
| Neon PostgreSQL Free | 100 CU-hours compute, 1 GB storage, 5 GB egress per project/month | Minimal; compute suspends after 5 minutes idle | €0 |
| Workload Identity Federation | No charge | Deploys only | €0 |
| GitHub Actions | Public repository minutes | CI and manual deploys | €0 |

Expected total: **€0.00/month**, assuming the free-tier allowances are not exhausted. The one
plausible non-zero line is a few cents of Cloud Run network egress from `europe-west1`, which
is outside the North America egress free allowance; API responses are small and private-group
volume should keep it under €1. Treat €0.00 as the target, not a hard cap; the budget alerts
make any drift visible.

The Artifact Registry repository is configured with an explicit cleanup policy in
[`infra/artifact-cleanup-policy.json`](../../infra/artifact-cleanup-policy.json): keep the five
most recent image versions and delete untagged versions older than seven days.

## Budget guardrails

- A billing budget named **SplitTogether monthly** is scoped to the `split-together-app`
  project, set to **€10/month**, with alerts at 50%, 80% and 100% of actual spend.
- A budget alert is a notification, not a hard spending cap. The Cloud Run maximum of three
  instances limits the blast radius of a traffic spike; Neon Free suspends compute rather
  than silently charging when its quota is exhausted.
- There is no GCS backup bucket. Neon's six-hour restore history is the recovery window;
  manual Neon branches can be created before risky migrations at no additional infrastructure
  cost, subject to the free-plan branch limit.

## What would break the €0 target

| Event | Effect | Mitigation |
| ----- | ------ | ---------- |
| Traffic exceeds Cloud Run's monthly free allowance | Per-request/CPU/memory charges | Keep max instances at 3; review budget alerts |
| Neon compute or egress quota is exhausted | Compute suspends until the next cycle; writes may be blocked when storage is full | Upgrade to a paid Neon plan only with explicit approval |
| Firebase Hosting exceeds 360 MB/day transfer | Spark plan serves an error until the quota resets | Small private audience; consider a paid plan only if needed |
| Artifact Registry grows beyond 0.5 GB | Storage charge per GB-month | Cleanup policy; keep image size small |
| Logs exceed 50 GiB/month | Logging ingestion charge | Do not log request bodies or tokens; default retention |
| Secret versions multiply | Charge above six active versions | Disable superseded versions after each rotation |
| Cloud Run minimum instances set above zero | Always-on CPU/memory charge | Keep `min-instances=0` |

The paid escape hatch is Neon Launch (usage-based, no fixed base fee; Neon illustrates a small
intermittent workload at roughly $15/month) plus Cloud Run usage above the free allowance.
Neither should be enabled without explicit approval.
