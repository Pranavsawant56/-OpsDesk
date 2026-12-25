# OpsDesk — Step 1: Complete Local Application Development Plan

**Project:** OpsDesk — IT Helpdesk & Incident Management System  
**Current scope:** Step 1 — Build and test the complete application locally.  
**Future scope:** Step 2 — Containerize and deploy on AWS EKS using the existing Production Kubernetes Platform strategy.  
**Status:** Proposed implementation blueprint, not a completed application.

## 1. Project idea and objective

OpsDesk is an internal company IT support portal. Employees report technical issues, administrators assign support engineers, engineers investigate and resolve tickets, and employees confirm whether the issue is fixed. The system records conversations, attachments, notifications and ticket history. Administrators can manage accounts, issue categories and reports.

The purpose of Step 1 is to build a working, database-backed application with real authentication, role-based authorization, responsive interfaces and end-to-end tests. We will finish local development before implementing AWS infrastructure. The application should be portable so that future deployment does not require changes to its core business logic.

### Scope boundaries

| Step 1 — Now | Step 2 — Later |
|---|---|
| React frontend and Flask REST API | Docker, ECR and EKS |
| XAMPP MariaDB/MySQL-compatible database | Managed AWS database (prefer RDS MariaDB or compatible MySQL) |
| Local file attachments | Amazon S3 |
| Local environment configuration | Terraform, VPC, IAM and Secrets Manager |
| Authentication, permissions and real workflows | Kubernetes namespaces, Helm, RBAC, quotas and HPA |
| Automated local tests, basic logging and health endpoints | GitHub Actions, SonarQube, Trivy, Prometheus, Grafana, Loki and production deployment |

No AWS resource, Docker container, Kubernetes cluster or paid cloud service is required in Step 1.

## 2. Technology stack

| Layer | Selected technology |
|---|---|
| UI | React + TypeScript + Vite |
| Styling | Tailwind CSS; accessible reusable components |
| Routing and API requests | React Router; a shared typed API client |
| Backend | Python + Flask, using application factory and blueprints |
| REST validation | Marshmallow or equivalent schema validator |
| Local database | XAMPP's MariaDB server (MySQL-compatible) |
| Database management | phpMyAdmin |
| ORM and schema migrations | SQLAlchemy, Flask-Migrate/Alembic |
| Database driver | PyMySQL |
| Authentication | JWT access and refresh tokens in HttpOnly cookies |
| Authorization | Server-side application RBAC and ticket-level ownership checks |
| Passwords | Werkzeug secure password hashing |
| Attachments | Local private upload directory via a storage service interface |
| Testing | pytest, Vitest, React Testing Library, Playwright |
| Version control | Git and GitHub |

XAMPP provides the database service and optional phpMyAdmin interface; Apache is not the Flask backend. React and Flask run as separate development processes. XAMPP commonly labels its MariaDB service "MySQL".

## 3. Local application architecture

```mermaid
flowchart LR
  U["Browser / User"] --> F["React + Vite :5173"]
  F -->|"Same-origin /api proxy"| B["Flask REST API :5000"]
  B -->|"SQLAlchemy / PyMySQL"| D[("XAMPP MariaDB :3306")]
  B --> S["Private local uploads"]
  A["phpMyAdmin via Apache"] --> D
```

- The frontend displays pages and calls the Flask API through the Vite proxy.
- Flask validates authentication, permissions and business rules, then performs database operations.
- MariaDB stores relational data persistently. Stopping or restarting the frontend and backend does not delete it.
- phpMyAdmin lets the developer inspect the database; application tables are maintained using migrations.
- Actual attachment bytes are stored outside the public frontend and their metadata is stored in the database.
- The browser never connects directly to the database.

### Proposed local ports

| Component | Address |
|---|---|
| Frontend | http://localhost:5173 |
| Flask backend | http://127.0.0.1:5000 |
| MariaDB | 127.0.0.1:3306 (confirm XAMPP settings) |
| phpMyAdmin | http://localhost/phpmyadmin (when Apache is running) |

Use a consistent localhost hostname for browser requests. For this first setup, run the backend on Windows alongside XAMPP; if using WSL, verify connectivity to the Windows host and avoid publicly exposing the database.

## 4. User accounts and access

### Employee
- Log in, view profile and change password.
- Create tickets with subject, category, priority, description and optional attachments.
- View and filter their own tickets.
- Add comments and download authorized attachments.
- Read notifications and track status history.
- Close a resolved ticket or reopen it with a reason.

### IT support engineer
- Log in and access assigned ticket queue.
- View and filter tickets by status, priority and category.
- Start investigation, add updates and attachments.
- Mark an assigned ticket resolved with a mandatory resolution note.
- View their own workload and resolution statistics.
- Also create and track their own support tickets as a requester.

### Administrator
- View all tickets and application-wide statistics.
- Create and manage employee/engineer/admin accounts; activate or deactivate accounts.
- Assign or reassign tickets to active engineers.
- Manage issue categories.
- Override ticket status only with a valid transition and a recorded reason.
- View and export authorized reports.
- View audit history and manage their own profile.

### Permission matrix

| Action | Employee | Engineer | Admin |
|---|---|---|---|
| Login and create own ticket | Yes | Yes | Yes |
| View ticket | Own only | Own or assigned | All |
| Comment / upload / download | Own tickets | Own or assigned | All |
| Assign or reassign | No | No | Yes |
| Start investigation / resolve | No | Assigned only | Yes, reason required |
| Close or reopen resolved ticket | Own only | Own as requester | Yes, reason required |
| Manage users / categories | No | No | Yes |
| View reports | Own summary | Assigned summary | All |
| View administrative audit logs | No | No | Yes |

Accounts are provisioned by the administrator rather than public registration, because this is an internal portal. Prevent an administrator from disabling the last active administrator. Never let a client choose or change its own role. Enforce authorization on every backend operation, not just by hiding UI controls.

## 5. Complete application features

| Module | Required functionality |
|---|---|
| Authentication | Login, logout, refresh session, current user, password change, deactivation handling |
| Dashboards | Role-specific totals, recent tickets, priority breakdown and workload |
| User management | Search, pagination, user creation, role assignment, account deactivation |
| Ticket management | Create, view, filter, sort and paginate tickets; assignment and status updates |
| Categories | Create, rename and deactivate categories; preserve historical tickets |
| Comments | Timestamped public ticket conversation, visible only to authorized users |
| Attachments | Screenshot/PDF upload, authorized download, file limits |
| Ticket history | Actor, previous/new status, assignment changes, reason and timestamps |
| Notifications | In-app alerts for assignments, comments, resolution and reopening; unread count |
| Reports | Counts by status/category/priority, resolution duration and CSV export for admin |
| Audit logs | Record administrative actions and security-relevant events |
| Profile | Account information and change password |
| Health and logging | Liveness, database readiness, structured backend logs and basic request metrics |

Categories seeded initially: Hardware, Software, Network, VPN/Access, Server, Database, Security, Other.

Priorities: Low, Medium, High, Critical. Priorities describe support impact; they do not automatically escalate permissions. No SLA engine, external integrations, chat, live email notification, public signup or multi-company tenancy in this first version. In-app notifications fulfill the notification requirement without SMTP configuration.

## 6. How the application works: end-to-end example

1. The administrator signs in and creates an employee account and engineer account.
2. Employee signs in and selects New Ticket.
3. They enter "Unable to connect to VPN", select Network, High priority, add description and optionally a screenshot.
4. The frontend validates required fields and submits the request to Flask. Flask validates independently, creates the ticket and stores it in MariaDB with an Open status.
5. The employee sees its generated ticket number, e.g. OPS-000001.
6. Admin views Open tickets, selects the ticket and assigns an active engineer.
7. The system changes the status to Assigned, records the action in history and creates an engineer notification.
8. Engineer starts work, changes status to In Progress and can add comments.
9. Engineer enters a resolution note and marks the ticket Resolved.
10. Employee receives an in-app notification and verifies the fix.
11. Employee closes the ticket if fixed, or reopens it with a reason. A reopened ticket returns to In Progress with its existing active assignee, or Open without one.
12. Dashboards and reports reflect the persisted changes. Refreshing the page or restarting Flask does not lose the ticket.

### Ticket state machine

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> Assigned: Admin assigns active engineer
  Assigned --> InProgress: Engineer starts work
  InProgress --> Resolved: Engineer records resolution
  Resolved --> Closed: Requester confirms
  Resolved --> InProgress: Reopen with active assignee
  Resolved --> Open: Reopen without active assignee
  Closed --> [*]
```

Rules:
- New tickets have no assignee and status Open.
- Admin may reassign an Assigned or In Progress ticket; retain its current status.
- Admin may unassign an Assigned/In Progress ticket with reason; status returns to Open.
- Only the assigned engineer or admin may start or resolve a ticket; resolution note is required.
- Resolve and close timestamps are recorded in UTC. Reopening clears the current resolution/closure fields while retaining history.
- Closed tickets are read-only; a new issue requires a new ticket. Resolved tickets can be reopened before closing.
- Ticket/history/notification operations commit together in a database transaction.
- Reject invalid or stale state changes with HTTP 409; use a version field to prevent concurrent updates from overwriting changes.
- No hard-deletion of tickets in normal use.

## 7. Frontend design template

### Visual identity
- Original enterprise support dashboard: dark navy sidebar, white/light gray content, clear blue actions.
- Status chips: Open (blue), Assigned (purple), In Progress (amber), Resolved (green), Closed (gray).
- Priority chips: Low (gray), Medium (blue), High (orange), Critical (red). Always show text, not color alone.
- Desktop-first responsive layout with collapsible navigation on smaller screens.
- Shared header with account menu and notification bell; accessible keyboard controls, clear focus and error messages.

### Layout wireframes

```text
LOGIN
+---------------------------------------------+
| OpsDesk              IT Support Portal      |
|                                             |
|         Email       [________________]      |
|         Password    [________________]      |
|                     [ Sign in        ]      |
|         Validation / login error            |
+---------------------------------------------+

ADMIN DASHBOARD
+----------------+----------------------------------------------+
| OpsDesk        | Dashboard                      Bell Profile  |
| Dashboard      +----------------------------------------------+
| All Tickets    | Total | Open | In Progress | Resolved        |
| Users          | Ticket trends      | Priority breakdown      |
| Categories     +----------------------------------------------+
| Reports        | Recent tickets                                |
| Audit Logs     | ID | Subject | Priority | Status | Assignee   |
| My Tickets     |                            [View ticket]      |
| Settings       |                                              |
+----------------+----------------------------------------------+

TICKET DETAILS
+--------------------------------------------------------------+
| OPS-000001 — Unable to connect to VPN     [High] [In Progress]|
| Requester / category / created date      Assigned engineer   |
| Description                              Allowed actions     |
| Attachments                              Status timeline      |
| Conversation:                                                 |
| Employee: VPN disconnects                                     |
| Engineer: Investigating                                       |
| [ Write a comment                                           ]|
| [Add attachment]                         [Post comment]       |
+--------------------------------------------------------------+
```

### Pages and behavior

| Route | Page | Main controls / content |
|---|---|---|
| /login | Login | Email, password, loading, invalid login message |
| /dashboard | Role dashboard | Counts, recent tickets, role-specific charts and work queue |
| /tickets | My tickets | Search, status/priority/category filters, pagination |
| /tickets/new | New ticket | Validated subject, category, priority, description, optional attachment |
| /tickets/:id | Ticket details | Comments, attachments, ticket history, permitted status actions |
| /assigned | Engineer queue | Assigned tickets, filters, open details |
| /admin/tickets | Admin ticket queue | All tickets, assignment and filters |
| /admin/users | User management | List, create, edit role/status, deactivate |
| /admin/categories | Categories | List, create, edit, deactivate |
| /admin/reports | Reports | Date range, charts, CSV export |
| /admin/audit-logs | Audit logs | Actor/action/date filters, pagination |
| /notifications | Alerts | Read/unread list, mark read |
| /profile | Profile | Current user and password change |
| /403 and fallback | Error pages | Unauthorized or not found; back link |

Protected routes restore the session via /api/auth/me. Navigation changes by role. All list pages support loading, empty, error and success states; forms disable repeat submission while pending. Destructive or important administrative actions require confirmation. No hardcoded dashboard numbers; charts must use API data.

## 8. Database design (XAMPP)

Database name: `opsdesk`. Test database: `opsdesk_test`. Use utf8mb4 character set, InnoDB engine, UTC timestamps and foreign keys. Use controlled string values rather than database-specific enums when possible; validate allowed statuses and priorities in Python. Apply unique constraints and database constraints where supported by the installed engine.

### Tables and columns

PK = primary key; FK = foreign key; UQ = unique; nullable fields marked (?).

| Table | Important fields / constraints |
|---|---|
| roles | id PK, name UQ (employee, engineer, admin) |
| users | id PK, name, email UQ, password_hash, role_id FK, is_active, token_version, created_at, updated_at |
| categories | id PK, name UQ, is_active, created_at |
| tickets | id PK, subject, description, category_id FK, priority, status, created_by FK, assigned_to FK (?), resolution_note (?), resolved_at (?), closed_at (?), version, created_at, updated_at |
| comments | id PK, ticket_id FK, author_id FK, message, created_at |
| attachments | id PK, ticket_id FK, uploaded_by FK, original_name, storage_key UQ, mime_type, size_bytes, created_at |
| ticket_history | id PK, ticket_id FK, actor_id FK, action, old_status (?), new_status (?), old_assignee_id FK (?), new_assignee_id FK (?), reason (?), created_at |
| notifications | id PK, user_id FK, ticket_id FK (?), type, message, read_at (?), created_at |
| audit_logs | id PK, actor_id FK (?), action, entity_type, entity_id (?), safe_details (?), request_id (?), created_at |
| refresh_sessions | id PK, user_id FK, token_jti_hash UQ, expires_at, revoked_at (?), created_at |

Generate display ticket number from its unique integer id (for example, OPS-000001) rather than relying on a race-prone count query. Normalize email addresses to lowercase. No plaintext password or raw session token in the database. Store timestamps consistently in UTC and convert for UI display.

### ER diagram

```mermaid
erDiagram
 ROLES ||--o{ USERS : grants
 USERS ||--o{ TICKETS : creates
 USERS o|--o{ TICKETS : assigned_to
 CATEGORIES ||--o{ TICKETS : categorizes
 TICKETS ||--o{ COMMENTS : contains
 USERS ||--o{ COMMENTS : authors
 TICKETS ||--o{ ATTACHMENTS : contains
 TICKETS ||--o{ TICKET_HISTORY : tracks
 USERS ||--o{ NOTIFICATIONS : receives
 USERS ||--o{ REFRESH_SESSIONS : owns
 USERS o|--o{ AUDIT_LOGS : acts
```

### Index and lifecycle strategy
- Unique indexes on roles.name, users.email, categories.name and attachments.storage_key.
- Index tickets by (created_by, created_at), (assigned_to, status), (status, priority), category_id and created_at.
- Index comments, history and attachments by ticket_id; notifications by (user_id, read_at, created_at).
- Retain users/categories referenced by tickets; deactivate instead of deleting. Engineer deactivation requires reassigning or unassigning their active tickets first.
- Use migrations for schema evolution; do not manually change tables after migrations are introduced.
- Keep development and test schemas separate, and seed roles/categories idempotently.

## 9. XAMPP database setup plan

1. Open XAMPP Control Panel and start MySQL (MariaDB) and Apache (for phpMyAdmin).
2. Open phpMyAdmin at http://localhost/phpmyadmin.
3. Confirm database service port and installed database engine/version.
4. Use a local privileged database account in phpMyAdmin to create databases and a dedicated application account. Example SQL (replace placeholders with a strong local password; do not commit it):

```sql
CREATE DATABASE opsdesk CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE DATABASE opsdesk_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'opsdesk_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_LOCAL_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON opsdesk.* TO 'opsdesk_app'@'localhost';
CREATE USER 'opsdesk_migrate'@'localhost' IDENTIFIED BY 'REPLACE_WITH_OTHER_PASSWORD';
GRANT ALL PRIVILEGES ON opsdesk.* TO 'opsdesk_migrate'@'localhost';
CREATE USER 'opsdesk_test'@'localhost' IDENTIFIED BY 'REPLACE_WITH_TEST_PASSWORD';
GRANT ALL PRIVILEGES ON opsdesk_test.* TO 'opsdesk_test'@'localhost';
```

Use the appropriate local host entry for the actual database connection; verify account matching if connecting via WSL. Do not expose port 3306 publicly or use root credentials for Flask. These commands are for a fresh local setup; inspect existing accounts/databases before running.

5. Create backend/.env using actual local values. Example configuration:

```dotenv
APP_ENV=development
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=opsdesk
DB_USER=opsdesk_app
DB_PASSWORD=REPLACE_WITH_LOCAL_PASSWORD
JWT_SECRET_KEY=REPLACE_WITH_RANDOM_SECRET
UPLOAD_DRIVER=local
UPLOAD_DIRECTORY=instance/uploads
MAX_UPLOAD_BYTES=5242880
```

Build SQLAlchemy connection URL programmatically using URL.create with driver mysql+pymysql, so special characters in passwords are handled correctly. Use separate migration credentials temporarily when running migrations/seed commands; never store them in the runtime frontend. Use a dedicated test connection for tests.

6. After implementing the Flask models and migration configuration, run `flask --app app db upgrade` with migration credentials. Run an idempotent seed CLI with administrator credentials supplied interactively, not hardcoded. Verify tables in phpMyAdmin.
7. Use `flask --app app run --port 5000` locally after the backend exists. Run the React development server with `npm run dev` after frontend setup.
8. Commit .env.example containing safe placeholders only; exclude .env, uploaded data, database dumps, virtual environments and node_modules from Git.

## 10. REST API contract

All endpoints below use prefix /api except health and metrics. Return JSON, ISO-8601 UTC timestamps, consistent errors and paginated results for lists. Use typed DTOs; never expose password hashes, token hashes or arbitrary ORM fields.

| Method | Route | Purpose / permission |
|---|---|---|
| POST | /api/auth/login | Validate credentials, set session cookies |
| POST | /api/auth/refresh | Rotate refresh token |
| POST | /api/auth/logout | Revoke session and clear cookies |
| GET | /api/auth/me | Current account |
| PATCH | /api/auth/password | Change own password, revoke old sessions |
| GET/POST | /api/users | Admin list/create |
| GET/PATCH | /api/users/:id | Admin view/edit role or active status |
| GET/POST | /api/categories | Authenticated list active; admin create |
| PATCH | /api/categories/:id | Admin update/deactivate |
| GET/POST | /api/tickets | Scoped listing/create |
| GET | /api/tickets/:id | Authorized ticket details |
| PATCH | /api/tickets/:id/assign | Admin assign/unassign/reassign with version |
| PATCH | /api/tickets/:id/status | Authorized state transition with version/reason |
| GET/POST | /api/tickets/:id/comments | Authorized conversation list/create |
| GET/POST | /api/tickets/:id/attachments | Authorized metadata list/upload |
| GET | /api/tickets/:id/attachments/:attachment_id | Authorized file download |
| GET | /api/tickets/:id/history | Authorized state history |
| GET | /api/dashboard/stats | Role-scoped counts |
| GET | /api/notifications | Own notifications |
| PATCH | /api/notifications/:id/read | Mark own notification read |
| PATCH | /api/notifications/read-all | Mark all own read |
| GET | /api/reports/tickets | Admin aggregate report |
| GET | /api/reports/tickets/export | Admin CSV export |
| GET | /api/audit-logs | Admin audit history |
| GET | /health/live | Process alive |
| GET | /health/ready | Verify database connection without revealing details |
| GET | /metrics | Basic request counters/latency for future internal monitoring; not a public user endpoint |

Ticket listing supports scope=mine, assigned or all (validated against role), search, status, priority, category_id, page and page_size (maximum 100), plus whitelisted sorting.

### Example request: create a ticket

```json
{
  "subject": "Unable to connect to VPN",
  "description": "The VPN disconnects when I sign in.",
  "category_id": 3,
  "priority": "high"
}
```

The requester id and status come from authenticated server context, not the request body. Example response (HTTP 201):

```json
{
  "data": {
    "id": 1,
    "ticket_number": "OPS-000001",
    "subject": "Unable to connect to VPN",
    "priority": "high",
    "status": "open",
    "assigned_to": null,
    "version": 1
  }
}
```

Example status change request: {"status":"resolved","resolution_note":"Updated the VPN configuration.","version":3}. Enforce authorization and state transition before committing.

Example error response:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Please correct the highlighted fields.",
    "fields": {"subject": "Subject is required."}
  }
}
```

HTTP codes: 200 successful read/update; 201 creation; 400 invalid input; 401 unauthenticated; 403 forbidden action; 404 missing or inaccessible resource; 409 duplicate/stale/invalid transition; 413 oversized upload; 415 unsupported type; 429 rate limit; 500 generic unexpected error. Do not expose stack traces or SQL errors to the browser.

## 11. Security and data rules

- Hash passwords; choose a reasonable minimum length (12 characters) and allow long passwords; never log passwords.
- Use short-lived access tokens and rotated refresh tokens, stored in HttpOnly cookies. Use CSRF tokens for state-changing requests, SameSite cookies, and Secure cookies when deployed over HTTPS. Local HTTP requires an explicitly development-only cookie setting.
- Check active account and current role/token version server-side. Revoke refresh sessions on login/session abuse, password changes, deactivation and role changes; invalidate access tokens on logout using session validation or equivalent revocation.
- Rate-limit login and sensitive operations. Avoid account enumeration. Use generic authentication failures.
- Validate ownership and assignment for every ticket, nested comment, history and attachment request; deny access by default.
- Validate types and lengths: subject 5–150 chars, description 10–5000, comment 1–2000, resolution/reopening note required for relevant transitions.
- Use ORM parameter binding, output encoding, strict JSON validation, safe CSV export against spreadsheet formula injection, and same-origin API proxy rather than broad CORS.
- Upload only validated PNG/JPEG/PDF files up to 5 MB each, with a maximum of five attachments per ticket. Verify file content, not just extension; reject executable formats. Generate random storage keys; never trust user filenames or paths. Download using authorization and attachment disposition. Limit request sizes.
- Keep file bytes private; provide explicit storage methods put/get/delete and store opaque storage keys. If upload fails, report it separately from successful ticket creation; clean up orphan files on failed metadata writes.
- Record important actor/action/time events without sensitive content in audit logs. Do not log passwords, JWTs, cookies, secrets or attachment bytes.
- Configure structured, request-correlated backend logs, liveness/readiness and bounded-cardinality request metrics; use a development-only private metrics endpoint and keep it internal in future deployment.
- Make application state persistent in the database, not in a backend process or browser memory.

## 12. Repository structure

```text
OpsDesk/
├── plan.md
├── README.md
├── .gitignore
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── layouts/
│   │   ├── pages/
│   │   │   ├── auth/
│   │   │   ├── employee/
│   │   │   ├── engineer/
│   │   │   └── admin/
│   │   ├── features/
│   │   │   ├── tickets/
│   │   │   └── notifications/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── context/
│   │   ├── routes/
│   │   ├── types/
│   │   └── App.tsx
│   ├── tests/
│   ├── vite.config.ts
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── extensions.py
│   │   ├── models/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── ticket_service.py
│   │   │   ├── notification_service.py
│   │   │   └── storage/
│   │   ├── security/
│   │   └── utils/
│   ├── migrations/
│   ├── tests/
│   ├── instance/uploads/   # ignored private local files
│   ├── .env.example
│   └── requirements.txt
├── e2e/
└── docs/
    ├── database.md
    ├── api.md
    └── testing.md
```

No terraform/, helm/, kubernetes/ or deployment workflows are needed until Step 2. Keep frontend and backend independent but in one Git repository.

## 13. Development roadmap (Step 1 only)

Complete and verify each subpart before starting the next.

### 1.1 — Project setup and requirements
- [ ] Create repository and folder structure.
- [ ] Install local prerequisites: Node.js, Python, Git and XAMPP.
- [ ] Create React TypeScript app, Flask factory, README and .gitignore.
- [ ] Define UI theme, roles, ticket states and API response conventions.
- **Done when:** React and Flask both start independently and the frontend can call a simple Flask API via the proxy.

### 1.2 — Database and models
- [ ] Start XAMPP and create databases/users.
- [ ] Configure environment-based SQLAlchemy connection.
- [ ] Implement all models, indexes and relationships.
- [ ] Generate and run initial Alembic migration.
- [ ] Create seed CLI for roles/categories and first admin.
- **Done when:** Tables appear in phpMyAdmin, migration and seed are repeatable, and data survives process restarts.

### 1.3 — Authentication and authorization
- [ ] Implement secure password hashing, login, logout, refresh, password change and /auth/me.
- [ ] Add CSRF, account validation, session revocation and role/ownership policies.
- [ ] Build login page, session restoration, protected routes and role-aware navigation.
- **Done when:** Three roles log in correctly and unauthorized actions fail in the API even when called directly.

### 1.4 — User and category management
- [ ] Implement admin user search/create/update/deactivate endpoints and pages.
- [ ] Implement category management and active-category lists.
- [ ] Add validations, audit events and last-admin protection.
- **Done when:** Admin creates employee and engineer accounts and categories; non-admin requests are rejected.

### 1.5 — Ticket management and business logic
- [ ] Implement ticket create/list/detail, role scopes, filters, pagination and history.
- [ ] Implement assignment/reassignment, workflow transitions and optimistic locking.
- [ ] Implement resolution/close/reopen behavior and atomic audit/history writes.
- [ ] Build ticket forms, lists, engineer queue, admin queue and detail page.
- **Done when:** A real ticket passes all states from creation to closure with correct permissions and persistent history.

### 1.6 — Comments and attachments
- [ ] Implement authorized comments and attachment metadata/upload/download APIs.
- [ ] Implement local storage adapter and validation/cleanup.
- [ ] Add conversation and attachment UI.
- **Done when:** Authorized users can share files/comments and other users cannot retrieve them even with guessed URLs.

### 1.7 — Notifications and dashboards
- [ ] Implement persistent notification events and mark-read operations.
- [ ] Build employee, engineer and admin dashboards from real API counts.
- [ ] Add charts, recent activity, priority breakdown and notification bell.
- **Done when:** Ticket changes update relevant dashboards and recipients receive persisted notifications.

### 1.8 — Reports, audit and profile
- [ ] Create authorized reporting queries, date filters and safe CSV export.
- [ ] Create admin audit log page and filters.
- [ ] Complete profile/password change.
- [ ] Define average resolution time as created_at to latest resolved_at for resolved/closed tickets in selected period; handle empty data explicitly.
- **Done when:** Reports match database records and access is enforced.

### 1.9 — Integration, testing and UI polish
- [ ] Test backend logic using pytest and dedicated XAMPP test schema.
- [ ] Write frontend component tests and Playwright role-based scenarios.
- [ ] Validate error, empty, loading, mobile and keyboard interaction states.
- [ ] Test invalid tokens, permission bypass attempts, file limits, duplicated data, stale updates and DB outage.
- **Done when:** Core end-to-end scenarios pass, build succeeds, API errors are handled and no known critical security/functional defects remain.

### 1.10 — Final local verification and handoff
- [ ] Verify clean local installation from README, migrations and seed.
- [ ] Test backup and restore into a separate local database; back up attachments too.
- [ ] Verify health endpoints, logging and local persistence.
- [ ] Document configuration, DB schema, API contracts and test commands.
- [ ] Commit reviewed code and mark local release milestone.
- **Done when:** A new developer can run the full application locally and complete all role workflows with no AWS dependency.

## 14. Acceptance test checklist

| Scenario | Expected result |
|---|---|
| Login with valid accounts | Each role receives correct dashboard |
| Wrong password / inactive account | Login rejected |
| Employee creates ticket | Row persisted with Open status and unique display ID |
| Another employee guesses ticket URL | Access denied and data not disclosed |
| Admin assigns active engineer | Assigned status and history/notification recorded |
| Unassigned engineer attempts update | Rejected |
| Assigned engineer starts and resolves | Valid transitions with resolution note |
| Employee closes or reopens resolved ticket | Correct state/history |
| Two clients update same ticket version | One succeeds; stale update returns 409 |
| Comment and attachment upload | Authorized records and file retrieval |
| Unsupported or oversized attachment | Rejected without partial metadata |
| Deactivate engineer with active work | Block until reassignment/unassignment |
| Deactivated user reuses token | Session rejected |
| Dashboard/report | Counts equal permitted database records |
| Restart backend/frontend | Tickets and attachments retained |
| Stop XAMPP | Readiness fails; API error handled gracefully |
| Fresh database migration and seed | Application starts without manual schema edits |
| Backup and restore | Data and files can be recovered in separate local environment |

Test data only: create demo employee, engineer and admin using locally entered passwords. Generate sample tickets of different categories and priorities. Never test against or reset the main opsdesk database in automated tests.

## 15. Future AWS compatibility (planning only)

Do not implement deployment yet. The design deliberately supports the following future changes:

| Local Step 1 | AWS Step 2 |
|---|---|
| XAMPP database | RDS MariaDB preferred for closest compatibility; evaluate compatible MySQL if needed |
| Local private uploads | Private Amazon S3 adapter |
| Local .env | Kubernetes configuration and Secrets Manager |
| Flask dev server | Production WSGI server inside a backend Docker image |
| Vite dev server | Built React static assets served by Nginx frontend container |
| Vite /api proxy | ALB/Ingress path routing or frontend reverse proxy |
| Local logs and health | Loki, Prometheus, Grafana and Kubernetes probes |

Keep the ORM and migrations engine-portable, use relative /api URLs, avoid machine-specific absolute paths, use environment-based configuration, separate database migration credentials, store no session state only in process memory, and keep file storage behind an interface.

Database migration later is not simply changing DB_HOST: check source and target MariaDB/MySQL versions, schema/collation compatibility and migrations; export/import or migrate data, transfer attachments, verify counts and application behavior, then switch credentials and endpoint. Do not migrate to PostgreSQL without an explicit cross-engine migration plan. Preserve local backups.

## 16. Definition of complete

Step 1 is complete only when the frontend, backend and XAMPP database form a real working application; three roles can log in; the full ticket lifecycle, comments, attachments, notifications, dashboards, admin tools, reports and audit trail operate on persistent data; permissions and tests pass; and instructions allow the local setup to be reproduced.

**Next action:** Start 1.1 (project setup and requirements), then complete 1.2 (database/models). The AWS DevOps deployment is a separate Step 2 after Step 1 is signed off.

