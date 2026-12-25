# OpsDesk — Application Development & AWS EKS Deployment Plan

## 1. Project overview

OpsDesk is a full-stack IT helpdesk and incident management system. Employees report technical issues, administrators assign tickets, and IT engineers investigate and resolve them. The application will be deployed across development, staging and production environments using a production-oriented Kubernetes platform on AWS EKS.

## 2. Technology stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Tailwind CSS, Nginx |
| Backend | Python Flask, Gunicorn, REST API |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Authentication | JWT, password hashing, application RBAC |
| File storage | Amazon S3 |
| Containerization | Docker, Docker Compose |
| Infrastructure | Terraform, AWS VPC, EKS, RDS, ECR |
| Deployment | Kubernetes, Helm, GitHub Actions |
| Security | SonarQube, Trivy, IAM, Secrets Manager, OIDC |
| Monitoring | Prometheus, Grafana, Loki, Alertmanager |

## 3. Frontend design template

Use a navy sidebar, light content area, blue primary buttons, responsive layouts and color-coded ticket statuses.

| Page | Features |
|---|---|
| Login | Email, password, authentication errors |
| Employee dashboard | My tickets, status summary, create ticket |
| Engineer dashboard | Assigned tickets, priority filters, resolution actions |
| Admin dashboard | Total/open/resolved tickets, charts, recent activity |
| Create ticket | Subject, category, priority, description, attachments |
| Ticket details | Comments, assignee, status, history, resolution |
| User management | Create users, assign roles, deactivate accounts |
| Categories | Manage issue categories |
| Reports | Ticket trends and resolution statistics |
| Audit logs | Administrative and security activity |

```text
+----------------+------------------------------------------+
| OpsDesk        | Admin Dashboard                  Profile |
| Dashboard      +------------------------------------------+
| Tickets        | Total | Open | In Progress | Resolved    |
| Incidents      +------------------------------------------+
| Users          | Weekly ticket activity chart             |
| Categories     +------------------------------------------+
| Reports        | Recent tickets                           |
| Audit Logs     | ID | Subject | Priority | Status         |
| Settings       |                                          |
+----------------+------------------------------------------+
```

## 4. User roles and permissions

| Permission | Employee | Engineer | Admin |
|---|---|---|---|
| Login and create tickets | Yes | Yes | Yes |
| View own tickets | Yes | Yes | Yes |
| View assigned tickets | No | Yes | Yes |
| View all tickets | No | No | Yes |
| Comment and attach files | Authorized tickets | Authorized tickets | Yes |
| Assign tickets | No | No | Yes |
| Resolve tickets | No | Assigned tickets | Yes |
| Close own resolved tickets | Yes | No | Yes |
| Manage users and categories | No | No | Yes |
| View audit logs | No | No | Yes |

Enforce permissions and ticket ownership on the backend, not merely in the UI. Application RBAC is separate from Kubernetes RBAC.

## 5. Application workflow

1. User logs in; Flask verifies the password hash and issues authentication tokens.
2. Employee creates a ticket with subject, description, category and priority (Low, Medium, High, Critical).
3. Flask validates the request, generates a ticket identifier and stores the ticket in PostgreSQL.
4. Administrator assigns an engineer; the system records the assignment and notification.
5. Engineer investigates, adds comments and updates the ticket status.
6. Engineer records a resolution; employee confirms and closes the ticket or reopens it if necessary.

```mermaid
flowchart TD
 A[Open] --> B[Assigned]
 B --> C[In Progress]
 C --> D[Resolved]
 D --> E[Closed]
 D --> C
```

## 6. Database design

| Table | Core fields |
|---|---|
| roles | id, name |
| users | id, name, email, password_hash, role_id, active |
| categories | id, name |
| tickets | id, subject, description, priority, status, created_by, assigned_to, category_id, created_at, updated_at |
| comments | id, ticket_id, user_id, message, created_at |
| attachments | id, ticket_id, s3_object_key, mime_type, uploaded_by |
| ticket_history | id, ticket_id, changed_by, old_status, new_status, timestamp |
| notifications | id, user_id, message, read_at |
| audit_logs | id, user_id, action, timestamp |

```mermaid
erDiagram
 ROLES ||--o{ USERS : grants
 USERS ||--o{ TICKETS : creates
 USERS o|--o{ TICKETS : assigned_to
 CATEGORIES ||--o{ TICKETS : categorizes
 TICKETS ||--o{ COMMENTS : contains
 TICKETS ||--o{ ATTACHMENTS : contains
 TICKETS ||--o{ TICKET_HISTORY : tracks
 USERS ||--o{ NOTIFICATIONS : receives
 USERS ||--o{ AUDIT_LOGS : generates
```

Use foreign keys, unique email addresses, indexes, transactions and Alembic migrations. Locally use a persistent Docker volume; on AWS use private Amazon RDS PostgreSQL. Store uploaded files in S3 and their metadata in PostgreSQL.

## 7. REST API blueprint

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/auth/login | Login |
| POST | /api/auth/refresh | Refresh token |
| GET | /api/auth/me | Current user |
| GET / POST | /api/users | List/create users (admin) |
| GET / POST | /api/tickets | List permitted tickets/create ticket |
| GET | /api/tickets/:id | Ticket details |
| PATCH | /api/tickets/:id/assign | Assign engineer |
| PATCH | /api/tickets/:id/status | Update status |
| POST | /api/tickets/:id/comments | Add comment |
| POST | /api/tickets/:id/attachments | Upload attachment |
| GET | /api/categories | List categories |
| GET | /api/dashboard/stats | Role-specific statistics |
| GET | /api/notifications | User notifications |
| GET | /api/audit-logs | Admin audit history |
| GET | /health/live | Liveness |
| GET | /health/ready | Readiness |
| GET | /metrics | Internal Prometheus metrics |

## 8. Local architecture

```mermaid
flowchart TD
 U[Browser] --> F[React and Nginx]
 F -->|API proxy| B[Flask and Gunicorn :5000]
 B --> D[PostgreSQL :5432]
 D --> V[Persistent Docker volume]
```

Start the completed local application with `docker compose up -d --build`. Use environment variables, an untracked local .env file and a committed .env.example without secrets.

## 9. AWS production architecture

```mermaid
flowchart TD
 U[Users] --> DNS[Route 53 DNS]
 DNS --> ALB[Application Load Balancer with ACM HTTPS]
 subgraph EKS[AWS EKS - private worker subnets]
 I[Ingress rules managed by AWS Load Balancer Controller]
 subgraph DEV[dev namespace]
 DF[Frontend pods]
 DB[Backend pods]
 end
 subgraph STG[staging namespace]
 SF[Frontend pods]
 SB[Backend pods]
 end
 subgraph PROD[prod namespace]
 PF[Frontend pods]
 PB[Backend pods]
 end
 I -. configures routing .-> ALB
 end
 ALB --> DF
 ALB --> DB
 ALB --> SF
 ALB --> SB
 ALB --> PF
 ALB --> PB
 DB --> RD[Dev PostgreSQL database]
 SB --> RS[Staging PostgreSQL database]
 PB --> RP[Production PostgreSQL database]
 PB --> S3[Private S3 attachments]
```

Route requests by environment hostname and path (`/` to frontend, `/api` to backend). Use private RDS subnets and restrict database access to authorized backend workloads. Use ECR for images, Secrets Manager for credentials, IAM workload identity for AWS access, and S3 for Terraform state. Keep monitoring endpoints private.

| Environment | Frontend replicas | Backend replicas | Database | Deployment |
|---|---:|---:|---|---|
| dev | 1 | 1 | opsdesk_dev | Automatic |
| staging | 2 | 2 | opsdesk_staging | After tests |
| prod | 3 | 3 | opsdesk_prod | Approval |

These are proposed starting values. For learning, one RDS instance with separate databases and credentials can reduce cost; stronger production isolation uses separate instances and clusters/accounts. Enable resource quotas, limit ranges, RBAC and network policies; enable HPA in staging and production.

## 10. Implementation roadmap (10 parts)

### Part 1 — Project preparation
- [ ] Finalize requirements, wireframes, roles and permissions.
- [ ] Design database schema and API contracts.
- [ ] Create GitHub repository and folder structure.

### Part 2 — Backend development
- [ ] Set up Flask, PostgreSQL, SQLAlchemy and Alembic.
- [ ] Implement JWT authentication and RBAC.
- [ ] Implement tickets, comments, attachments, notifications and audit logs.
- [ ] Implement health and metrics endpoints.
- [ ] Write backend unit and integration tests.

### Part 3 — Frontend development
- [ ] Set up React, TypeScript and Tailwind CSS.
- [ ] Build login and role-specific dashboards.
- [ ] Build ticket creation, details, user management and reports.
- [ ] Integrate REST APIs and test frontend behavior.

### Part 4 — Docker implementation
- [ ] Create frontend and backend Dockerfiles.
- [ ] Configure Nginx API proxy and Docker Compose.
- [ ] Configure persistent volumes and container networking.
- [ ] Test the complete application locally.

### Part 5 — AWS infrastructure
- [ ] Configure Terraform remote state and modules.
- [ ] Create VPC, subnets, routes, IAM and security groups.
- [ ] Provision EKS, node groups, RDS, ECR, S3 and Secrets Manager.

### Part 6 — Kubernetes and Helm
- [ ] Create dev, staging and prod namespaces.
- [ ] Configure RBAC, ServiceAccounts, ResourceQuota, LimitRange and network policies.
- [ ] Create frontend Helm chart and extend Flask Helm chart.
- [ ] Configure environment-specific values, migration Jobs, probes and rolling updates.

### Part 7 — CI/CD and DevSecOps
- [ ] Configure GitHub Actions and AWS OIDC.
- [ ] Run tests, SonarQube quality gate and Trivy scans.
- [ ] Build images once, tag by commit SHA and push to ECR.
- [ ] Deploy to dev, test, promote to staging and require production approval.

### Part 8 — Networking and scaling
- [ ] Install AWS Load Balancer Controller and configure Ingress.
- [ ] Configure Route 53 and ACM HTTPS.
- [ ] Configure HPA and node autoscaling; perform load tests.

### Part 9 — Monitoring and logging
- [ ] Install Prometheus, Grafana, Loki and a supported log collector.
- [ ] Collect Flask and Kubernetes metrics and logs.
- [ ] Configure dashboards and Alertmanager alerts.

### Part 10 — Production readiness
- [ ] Test database backup and restore, rollback and security.
- [ ] Simulate pod failures and troubleshoot.
- [ ] Optimize costs, document architecture and demonstrate the project.

## 11. Repository structure

```text
OpsDesk/
├── frontend/
│   ├── src/{components,pages,layouts,services,hooks,context,types}/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── backend/
│   ├── app/{models,routes,services,middleware,utils}/
│   ├── migrations/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── terraform/
├── kubernetes/
├── helm/
│   ├── frontend-chart/
│   └── flask-chart/
├── monitoring/
├── scripts/
├── docs/
├── .github/workflows/
├── docker-compose.yml
├── sonar-project.properties
├── .env.example
├── .gitignore
└── README.md
```

## 12. CI/CD workflow

```mermaid
flowchart TD
 A[GitHub push] --> B[Automated tests]
 B --> C[SonarQube quality gate]
 C --> D[Docker build and Trivy scan]
 D --> E[Amazon ECR]
 E --> F[Helm deploy to dev]
 F --> G[Smoke tests]
 G --> H[Promote same images to staging]
 H --> I[Integration and load tests]
 I --> J[Production approval]
 J --> K[Helm rolling deployment]
 K --> L[Monitoring and alerts]
```

Use immutable image references, environment-specific configuration, controlled database migrations and backward-compatible schema changes. Do not assume application rollback automatically reverses database migrations.

## 13. Estimated timeline

| Phase | Days |
|---|---:|
| Planning | 2 |
| Backend | 5 |
| Frontend | 5 |
| Docker | 2 |
| AWS infrastructure | 4 |
| Kubernetes and Helm | 4 |
| CI/CD and DevSecOps | 3 |
| Networking and scaling | 3 |
| Monitoring and logging | 3 |
| Production testing | 3 |
| **Total** | **34** |

This is a learning estimate, not a fixed deadline. EKS, RDS, NAT Gateway, ALB and other AWS resources can incur ongoing charges. Build locally first, configure budget alerts and remove unused resources.

## 14. Final deliverables

- Functional React, Flask and PostgreSQL application.
- AWS EKS deployment across three environments.
- Terraform infrastructure and automated CI/CD.
- Security scanning, access controls and secret management.
- Monitoring, logging, autoscaling, backup and rollback demonstrations.
- Documented GitHub repository for a DevOps portfolio.

**Next step:** Part 1 — finalize requirements, database schema, UI design and repository setup. Reuse existing Kubernetes and Helm work after verifying compatibility.
