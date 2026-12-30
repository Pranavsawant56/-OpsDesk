# OpsDesk project guide

OpsDesk is an IT support portal. Employees report problems, administrators route tickets, and engineers record the work and resolution. The requester can accept the resolution or reopen the ticket. This guide describes the working tree as of 29 December 2026. Cloud resources and deployment outcomes require separate verification.

[Architecture](#architecture) · [Ticket workflow](#ticket-workflow) · [Local setup](#local-setup) · [Docker Compose](#docker-compose) · [Configuration](#configuration) · [API](#api) · [Data model](#data-model) · [Testing](#testing) · [AWS and Kubernetes](#aws-and-kubernetes) · [Delivery](#delivery) · [Operations](#operations) · [Project tree](#project-tree)

## Architecture

```text
Browser running React
  ├── Windows development → Vite :5173
  ├── Compose             → localhost:8080 → Nginx :80
  └── AWS                 → ALB ingress → frontend Service → Nginx :80
                                │
             Each UI server proxies /api/* to Flask :5000
                                ├── SQLAlchemy → MySQL or MariaDB :3306
                                └── Attachment bytes → private directory or S3
```

| Area | Implementation and entry points |
| --- | --- |
| Browser | React 19, React Router 7, TypeScript, Tailwind CSS 4 and Vite 8. [main.tsx](frontend/src/main.tsx) handles session state and routing. [api.ts](frontend/src/api.ts) handles HTTP requests and refresh. |
| Screens | [login.tsx](frontend/src/login.tsx) handles sign-in, [tickets.tsx](frontend/src/tickets.tsx) handles queues and details, and [pages.tsx](frontend/src/pages.tsx) contains dashboard and management views. [ui.tsx](frontend/src/ui.tsx) and [style.css](frontend/src/style.css) provide shared presentation. |
| Server | [create_app](backend/app/__init__.py) configures Flask 3, database connections, JWT cookies, request handling and metrics. Containers run Gunicorn with one worker as UID 10001. |
| Business logic | [auth.py](backend/app/auth.py) manages authentication and seeding. [common.py](backend/app/common.py) supplies shared validation and helpers. [tickets.py](backend/app/tickets.py), [admin.py](backend/app/admin.py) and [reports.py](backend/app/reports.py) implement API operations. |
| Persistence | Flask-SQLAlchemy with PyMySQL, Flask-Migrate and Alembic. [storage.py](backend/app/storage.py) validates files with Pillow or pypdf and uses local storage or boto3. |

## Ticket workflow

| User | Screens and actions |
| --- | --- |
| All signed-in users | Open the dashboard, create a ticket at `/tickets/new`, track personal requests at `/tickets`, inspect `/tickets/:id`, read notifications and change a password under Profile. |
| Engineer | Use `/assigned` to find assigned work, start it and submit a resolution note. |
| Administrator | Route work at `/admin/tickets`. Manage users and categories, export reports and inspect audit logs under `/admin`. |

1. Submit a subject, description, active category and priority (`low`, `medium`, `high` or `critical`). The ticket starts as `open`.
2. An administrator selects an engineer. The ticket becomes `assigned`. Unassigning requires a reason and returns it to `open`.
3. The assigned engineer moves it to `in_progress`, then to `resolved` with a resolution note. Participants can add comments and attachments while the ticket is writable.
4. The requester closes the ticket or reopens it with a reason. Reopening clears the resolution and returns it to `in_progress` if the assigned engineer is still eligible, otherwise to `open`. Closed tickets are read-only. Administrator status changes require a reason.

Assignment and status updates carry the current ticket `version`. On HTTP 409, reload the ticket and check its status and assignee before retrying. The server enforces permissions even when a screen is hidden.

## Local setup

Use Windows with Python 3.12 or 3.13, Node.js 22.12+, npm and XAMPP MySQL. Start commands below in the repository root.

1. Start MySQL and prepare an empty `opsdesk` database. Review [database setup and recovery](docs/database.md) before using an existing database.
2. Create private `backend/.env.setup` containing `DATABASE_URL=mysql+pymysql://<admin>:<encoded-password>@127.0.0.1:3306/opsdesk`. Replace the placeholders and URL-encode special characters in credentials.
3. Run `.\Start-OpsDesk.cmd` in PowerShell. The launcher installs dependencies, provisions runtime, migration and test accounts, migrates the schema and prompts for the initial administrator email and password (12–256 characters). Preserve the generated private `backend/.env` and `backend/.env.accounts`.
4. Sign in at [the local UI](http://127.0.0.1:5173), create an employee and an engineer, and check the ticket workflow in separate browser profiles. Keep one hostname throughout the session so cookies match.
5. Stop the launcher with Ctrl+C before switching to the daily manager. Leave MySQL running.

| Action | PowerShell | WSL with Windows interop |
| --- | --- | --- |
| Start or reuse | `.\opsdesk.cmd start` | `./opsdesk start` |
| Check | `.\opsdesk.cmd status` | `./opsdesk status` |
| Restart | `.\opsdesk.cmd restart` | `./opsdesk restart` |
| Stop | `.\opsdesk.cmd stop` | `./opsdesk stop` |

The manager uses the existing Windows virtual environment and Vite installation. It stops only workers it owns. Run migrations and tests separately. For manual installation and temporary migration credentials see [README](README.md).

## Docker Compose

Create a private root `.env.docker` with `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_ROOT_PASSWORD` and `JWT_SECRET_KEY`. Use separate random passwords. [Compose](compose.yaml) references fixed local image tags and has no build directives. For a fresh database run the following from the root.

```sh
docker build -t opsdesk-backend:1.0.0 ./backend
docker build -t opsdesk-frontend:1.0.0 ./frontend
docker compose --env-file .env.docker up -d db
docker compose --env-file .env.docker run --rm backend python -m flask --app app db upgrade
docker compose --env-file .env.docker run --rm backend python -m flask --app app seed
docker compose --env-file .env.docker up -d
docker compose --env-file .env.docker ps
```

Open [Nginx](http://127.0.0.1:8080) and check [API readiness](http://127.0.0.1:5002/health/ready). MariaDB 10.11 uses `db_data_v2` and private files use `uploads`. Stop with `docker compose --env-file .env.docker down`. Adding `-v` deletes the named volumes. Changing initialization variables does not update accounts in an existing database volume.

## Configuration

| Setting | Meaning |
| --- | --- |
| `APP_ENV` | Use `development` for local HTTP. Other values enable secure cookies and require HTTPS for browser sessions. |
| `JWT_SECRET_KEY` | At least 32 random characters. Keep stable across restarts and replicas. |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Local defaults are 127.0.0.1, 3306, opsdesk and opsdesk_app. Supply the password privately. |
| `DB_SSL_CA` | Path to a readable CA file. Required in S3 mode. The container includes `/app/certs/rds-ca.pem`. |
| `UPLOAD_DRIVER`, `UPLOAD_DIRECTORY` | Default local storage uses `instance/uploads` under the backend. Keep uploads outside public web roots. |
| `S3_BUCKET`, `S3_PREFIX`, `AWS_REGION` | For `s3`, supply a bucket and one of `dev`, `staging`, `prod` as prefix. Region defaults to `ap-south-1`. |
| `MAX_UPLOAD_BYTES` | Defaults to 5 MiB and cannot exceed 5,242,880 bytes. Supported extensions are PDF, JPG, JPEG and PNG. Encrypted or empty PDFs fail validation. |

Use [the environment template](backend/.env.example) for manual setup. Keep credentials, state files, database dumps and uploads out of Git.

## API

Use relative /api paths via Vite. All writes need X-OpsDesk set to 1. Authenticated writes also need X-CSRF-TOKEN from csrf_access_token, or csrf_refresh_token for refresh. JWT cookies are HttpOnly. Access lasts 15 minutes and rotating refresh lasts seven days. Use JSON except for multipart uploads. Responses contain data and lists include page, page_size (1–100) and total. Failures include error.code and error.message. Refresh the ticket on 409.

| Path under /api | Operations |
|---|---|
| /auth/login, /auth/refresh, /auth/logout | POST email and password for login, empty body for others |
| /auth/me, /auth/password | GET profile, PATCH current_password and password |
| /users, /users/{id} | Admin GET with search, role, active=1 or by ID. POST name, email, password, role. PATCH role or is_active |
| /categories, /categories/{id} | GET active or admin all=1. Admin POST name, PATCH name or is_active |
| /tickets | GET scope mine, assigned or all with search, priority, category_id, status, sort and order. POST subject, description, category_id and priority |
| /tickets/{id} | GET own, assigned or admin detail |
| /tickets/{id}/assign | Admin PATCH version and assigned_to, null with reason to unassign |
| /tickets/{id}/status | PATCH version and status in_progress, resolved, closed or reopen. Provide resolution_note for resolution and reason for reopen or admin overrides |
| /tickets/{id}/comments, /history, /attachments under the same ticket | GET lists. POST message to comments or multipart file to attachments. GET attachments/{id} downloads |
| /notifications | GET optional unread=1. PATCH /notifications/{id}/read or /notifications/read-all |
| /dashboard/stats | GET own, assigned or global summary by role |
| /reports/tickets, /reports/tickets/export | Admin GET aggregates or CSV. Optional from and to inclusive UTC creation dates YYYY-MM-DD. Average hours uses latest resolution for currently resolved or closed tickets |
| /audit-logs | Admin GET with actor_id, action, from and to |

Login, refresh and password changes have limits of 12, 30 and 6 requests per minute respectively. Rate limits are process-local. Use the UI origin for cookie-authenticated requests.

## Data model

[Models](backend/app/models.py) share an integer primary key and UTC creation time. Compare schema changes with the [initial migration](backend/migrations/versions/0001_initial.py). The following columns are additional to `id` and `created_at`.

| Table | Additional columns |
| --- | --- |
| roles | name |
| users | name, email, password_hash, role_id, is_active, token_version, updated_at |
| categories | name, is_active |
| tickets | subject, description, category_id, priority, status, created_by, assigned_to, resolution_note, resolved_at, closed_at, version, updated_at |
| comments | ticket_id, author_id, message |
| attachments | ticket_id, uploaded_by, original_name, storage_key, mime_type, size_bytes |
| ticket_history | ticket_id, actor_id, action, old_status, new_status, old_assignee_id, new_assignee_id, reason |
| notifications | ticket_id, user_id, type, message, read_at |
| audit_logs | actor_id, action, entity_type, entity_id, safe_details, request_id |
| refresh_sessions | user_id, token_jti_hash, expires_at, revoked_at |

A user belongs to a role. A ticket references a category, a requester and an optional assignee. Comments, file metadata and transition history refer back to the ticket. The storage key points to the file bytes. Notifications track each recipient’s read state, while audit logs link actions to request IDs.

## Testing

Run `.\Verify-OpsDesk.cmd` after Windows setup. **The test suite drops and recreates tables in `opsdesk_test`.** Keep that database disposable and stop any existing browser test API first.

| Scope | How to run | What to check |
| --- | --- | --- |
| Backend | In the activated backend environment, set `TEST_DB_PASSWORD` and run `python -m pytest -q`. | Ticket flow, provisioning, launcher and service manager tests. |
| UI | In frontend, run `npm ci`, `npm test` and `npm run build`. | Vitest components, TypeScript checks and production bundle. |
| Browser | Follow [testing instructions](docs/testing.md) with matching temporary `BROWSER_TEST_PASSWORD` in both terminals. Start `python browser_test.py` in backend. Run `npx playwright install chromium` and `npm run e2e` in frontend. | Playwright uses the test API on 5001 and Vite on 5174. |
| Manual acceptance | Exercise all three roles and reopen a resolved ticket. | Verify stale updates, access after reassignment, attachment downloads after restart and report totals. |

## AWS and Kubernetes

The repository targets separate `dev`, `staging` and `prod` namespaces. Review account-specific ARNs, endpoints, image repositories, bucket names, ingress settings and Terraform backend configuration before reuse.

### Infrastructure dependencies

- [Bootstrap](infra/terraform/bootstrap/main.tf) defines the encrypted, versioned S3 state bucket with public access blocked. [Platform](infra/terraform/platform/main.tf) composes the modules using the [remote backend](infra/terraform/platform/backend.tf). Platform requires Terraform 1.10 or newer below 2.0 and AWS provider 6.x.
- `network` configures VPC routing and NAT. `iam` defines infrastructure and team roles. `eks` defines the cluster, node group, access entries, CNI, add-ons and metrics server configuration.
- `data` provisions RDS MariaDB and attachment storage. `app-iam` supplies application permissions. `load-balancer` contains controller IAM configuration.
- `ecr` manages image repositories. `github-iam` and `codebuild-runner` support workflow access and deployment runners. Review the GitHub connection and platform inputs before planning.
- For an existing environment, confirm the AWS identity and state location first. Run `terraform init`, `terraform validate` and `terraform plan` from the appropriate root. Review the plan before applying any changes.

### First deployment

1. Prepare the cluster, controller, namespaces, quotas, role bindings, CI permissions and service accounts from [kubernetes](kubernetes). Confirm the environment’s database and storage permissions.
2. Supply `opsdesk-backend-secrets` and `opsdesk-migration-secrets` privately in the target namespace. Check the database host, schema, CA path and image tag in the environment-specific manifests.
3. Use the matching migration Job and verify completion. Use the seed Pod for initial account setup. These resources live outside the Helm chart and have their own image references.
4. Validate the chart with the matching values file. For example, run these read-only checks from the repository root.

```sh
helm lint helm/opsdesk -f helm/opsdesk/values-dev.yaml
helm template opsdesk helm/opsdesk --namespace dev -f helm/opsdesk/values-dev.yaml
```

5. Install the initial `opsdesk` release in each namespace with the approved frontend and backend image tags. The chart supplies Deployments, ClusterIP Services, application and Nginx ConfigMaps, and an optional backend HPA. The namespace selects the S3 prefix. Dev enables autoscaling over the base defaults.
6. Configure the matching ingress separately and verify HTTPS, sign-in, ticket creation and attachment retrieval. Check monitoring targets before promotion.

## Delivery

[CI](.github/workflows/ci.yml) runs on pushes and pull requests to main and manual dispatch. Backend and frontend jobs collect coverage and the frontend job builds the bundle. On main, the workflow includes SonarQube analysis, container smoke tests, Trivy scans and publication of scanned images to ECR. The `published-release` artifact records the tag `<40-character-commit-sha>-<run-id>-<attempt>`.

[Deployment](.github/workflows/deploy.yml) accepts a trusted CI release or a manually supplied published tag. It validates the tag and source commit, authenticates to AWS, connects to EKS and promotes the same pair of images through **dev → staging → prod** on CodeBuild runners. Each stage checks namespace access, validates the chart, upgrades the release and verifies both rollouts, image references and Helm status.

The workflow uses `helm upgrade` without `--install`, waits up to five minutes and requests rollback on failure. It assumes the release already exists. Plan database changes separately because Helm rollback does not reverse migrations. Review GitHub settings for `AWS_ACCOUNT_ID`, `AWS_REGION`, `ECR_PUBLISH_ROLE_ARN`, `AWS_DEPLOY_ROLE_ARN` and `EKS_CLUSTER_NAME`. Environment protection rules are configured outside the repository.

## Operations

| Symptom or task | First checks |
| --- | --- |
| Local startup fails | Inspect `startup.log` and `backend/instance/manager`. Check XAMPP, credentials and ports 5000 and 5173. |
| API unavailable | Query `/health/live` directly on Flask for process health and `/health/ready` for database readiness. If only readiness fails, check connectivity, credentials and database TLS. |
| Sign-in or writes fail | Check hostname consistency, HTTPS in production, cookie expiry, CSRF and the custom request header. Inspect the API response and request ID. |
| Upload fails | Check size and format, local directory permissions or S3 prefix and role access. Confirm the proxy accepts the request body. |
| Cluster rollout stalls | Check `helm status opsdesk -n dev`, `kubectl get pods -n dev` and `kubectl get events -n dev --sort-by=.metadata.creationTimestamp`. Substitute the affected namespace. |
| Backup and restore | Preserve the database and matching attachment bytes together. Follow the [recovery drill](docs/database.md) in isolation and verify sample downloads. |

Development exposes loopback-only JSON counters at `/metrics`. Prometheus uses `/internal/metrics` on the backend. Keep that endpoint internal. [Monitoring manifests](kubernetes/monitoring) cover Prometheus, Grafana configuration, ServiceMonitor discovery, Alloy log collection and Loki. [Alert rules](kubernetes/monitoring/opsdesk-alerts.yaml) cover backend availability, high error rate and slow API responses.

## Project tree

This snapshot includes tracked and non-ignored untracked files, including root-level scratch files. It excludes Git internals, ignored local configuration, credentials, installed dependencies, caches, logs, build output, Terraform state and empty directories. The planning documents, checklist and code review are historical references.

```text
OpsDesk/
├── .github/
│   ├── workflows/
│   │   ├── aws-oidc-test.yml
│   │   ├── aws-runner-test.yml
│   │   ├── ci.yml
│   │   └── deploy.yml
│   └── actionlint.yaml
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── admin.py
│   │   ├── auth.py
│   │   ├── common.py
│   │   ├── models.py
│   │   ├── reports.py
│   │   ├── storage.py
│   │   └── tickets.py
│   ├── certs/
│   │   └── rds-ca.pem
│   ├── migrations/
│   │   ├── versions/
│   │   │   └── 0001_initial.py
│   │   ├── alembic.ini
│   │   ├── env.py
│   │   └── script.py.mako
│   ├── tests/
│   │   ├── restart_probe.py
│   │   ├── test_flow.py
│   │   ├── test_manager.py
│   │   ├── test_setup.py
│   │   └── test_start_local.py
│   ├── .dockerignore
│   ├── .env.example
│   ├── browser_test.py
│   ├── clean_verify.py
│   ├── Dockerfile
│   ├── manage_local.py
│   ├── requirements-runtime.txt
│   ├── requirements.txt
│   ├── setup_local.py
│   ├── start_local.py
│   └── verify_local.py
├── docs/
│   ├── api.md
│   ├── database.md
│   └── testing.md
├── frontend/
│   ├── src/
│   │   ├── api.ts
│   │   ├── login.tsx
│   │   ├── main.tsx
│   │   ├── pages.tsx
│   │   ├── style.css
│   │   ├── tickets.tsx
│   │   └── ui.tsx
│   ├── tests/
│   │   ├── browser/
│   │   │   └── workflow.spec.ts
│   │   ├── render.mjs
│   │   └── ui.test.tsx
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── index.html
│   ├── nginx.conf
│   ├── nginx.local.conf
│   ├── package-lock.json
│   ├── package.json
│   ├── playwright.config.ts
│   ├── tsconfig.json
│   └── vite.config.ts
├── helm/
│   └── opsdesk/
│       ├── templates/
│       │   ├── _helpers.tpl
│       │   ├── backend-deployment.yaml
│       │   ├── backend-hpa.yaml
│       │   ├── backend-service.yaml
│       │   ├── configmap.yaml
│       │   ├── frontend-deployment.yaml
│       │   ├── frontend-service.yaml
│       │   └── nginx-configmap.yaml
│       ├── Chart.yaml
│       ├── values-dev.yaml
│       ├── values-prod.yaml
│       ├── values-staging.yaml
│       └── values.yaml
├── infra/
│   └── terraform/
│       ├── bootstrap/
│       │   ├── .terraform.lock.hcl
│       │   ├── main.tf
│       │   ├── outputs.tf
│       │   ├── providers.tf
│       │   └── versions.tf
│       ├── modules/
│       │   ├── app-iam/
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   ├── codebuild-runner/
│       │   │   ├── iam.tf
│       │   │   ├── main.tf
│       │   │   ├── network.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   ├── data/
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   ├── s3.tf
│       │   │   └── variables.tf
│       │   ├── ecr/
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   ├── eks/
│       │   │   ├── access-entries.tf
│       │   │   ├── addons.tf
│       │   │   ├── cni.tf
│       │   │   ├── main.tf
│       │   │   ├── metrics-server.tf
│       │   │   ├── node-group.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   ├── github-iam/
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   ├── iam/
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   ├── team-roles.tf
│       │   │   └── variables.tf
│       │   ├── load-balancer/
│       │   │   ├── iam-policy.json
│       │   │   ├── main.tf
│       │   │   ├── outputs.tf
│       │   │   └── variables.tf
│       │   └── network/
│       │       ├── main.tf
│       │       ├── nat.tf
│       │       ├── outputs.tf
│       │       ├── private-routing.tf
│       │       ├── routing.tf
│       │       └── variables.tf
│       └── platform/
│           ├── .terraform.lock.hcl
│           ├── backend.tf
│           ├── eks-inputs.tf
│           ├── github-connection.tf
│           ├── github-inputs.tf
│           ├── main.tf
│           ├── providers.tf
│           └── versions.tf
├── kubernetes/
│   ├── migrations/
│   │   ├── dev-job.yaml
│   │   ├── prod-job.yaml
│   │   └── staging-job.yaml
│   ├── monitoring/
│   │   ├── alloy-rbac.yaml
│   │   ├── alloy-values.yaml
│   │   ├── loki-datasource.yaml
│   │   ├── loki-values.yaml
│   │   ├── namespace.yaml
│   │   ├── opsdesk-alerts.yaml
│   │   ├── opsdesk-servicemonitor.yaml
│   │   └── prometheus-values.yaml
│   ├── namespaces/
│   │   ├── dev.yaml
│   │   ├── prod.yaml
│   │   └── staging.yaml
│   ├── networking/
│   │   ├── aws-load-balancer-controller/
│   │   │   └── serviceaccount.yaml
│   │   └── ingress/
│   │       ├── dev-ingress.yaml
│   │       ├── prod-ingress.yaml
│   │       └── staging-ingress.yaml
│   ├── quotas/
│   │   ├── dev/
│   │   │   ├── limitrange.yaml
│   │   │   └── resourcequota.yaml
│   │   ├── prod/
│   │   │   ├── limitrange.yaml
│   │   │   └── resourcequota.yaml
│   │   └── staging/
│   │       ├── limitrange.yaml
│   │       └── resourcequota.yaml
│   ├── rbac/
│   │   ├── ci/
│   │   │   ├── dev.yaml
│   │   │   ├── prod.yaml
│   │   │   └── staging.yaml
│   │   ├── cluster/
│   │   │   ├── cluster-viewer-binding.yaml
│   │   │   └── cluster-viewer.yaml
│   │   ├── dev/
│   │   │   ├── developer-binding.yaml
│   │   │   ├── developer-role.yaml
│   │   │   ├── devops-binding.yaml
│   │   │   ├── devops-role.yaml
│   │   │   ├── qa-binding.yaml
│   │   │   └── qa-role.yaml
│   │   ├── prod/
│   │   │   ├── devops-binding.yaml
│   │   │   └── devops-role.yaml
│   │   ├── serviceaccounts/
│   │   │   ├── dev.yaml
│   │   │   ├── prod.yaml
│   │   │   └── staging.yaml
│   │   └── staging/
│   │       ├── devops-binding.yaml
│   │       ├── devops-role.yaml
│   │       ├── qa-binding.yaml
│   │       └── qa-role.yaml
│   └── seeding/
│       ├── dev-seed.yaml
│       ├── prod-seed.yaml
│       └── staging-seed.yaml
├── .gitignore
├── =23,
├── CHECKLIST.md
├── CODE_REVIEW.md
├── compose.yaml
├── idrivers
├── Linting
├── opsdesk
├── opsdesk.cmd
├── opsdesk.md
├── OpsDesk_Project_Plan.md
├── plan (1).md
├── README.md
├── s -A
├── sonar-project.properties
├── Start-OpsDesk.cmd
└── Verify-OpsDesk.cmd
```
