# OpsDesk application review

Reviewed 24 December 2026. Scope covers the local application, launch and verification paths, migration 0001, source tests and dependency manifests. The README identifies `plan (1).md` as the Step 1 plan. I used it and `OpsDesk_Project_Plan.md` to distinguish local requirements from future deployment work. Locations below use post-edit lines. No confirmed Critical issue. High denotes a security boundary or significant data risk, Medium a correctness or scaling problem, Low a limited impact and Informational a planning item.

## Architecture and business rules

React Router restores the current account and gates navigation. Vite proxies relative API requests to Flask. The API verifies cookie JWTs, CSRF on writes, account state, token version and database sessions. Employees can see their requests, engineers also see assigned tickets and admins manage all queues, users, categories, audit and exports. Ticket writes use row locks and version checks. Assignment, investigation, resolution and closure preserve history. Reopening a resolved ticket requires a reason and checks the assignee again. Closed tickets are read-only.

SQLAlchemy persists ten InnoDB tables. Attachments use private files and database metadata. Ticket changes, audit entries and notifications commit together. The app checks upload size, format and count, sanitizes names, generates storage keys and authorizes downloads. No obvious SQL string interpolation of request data, raw HTML rendering or embedded runtime password was found in reviewed application source. This was a defensive source review and functional check. Secrets, Git history and live records were outside verification.

## Confirmed findings

| ID | Severity | File and line | Cause and impact | Recommended solution | Status |
|---|---|---|---|---|---|
| SEC-01 | High | backend/app/admin.py:40,70,103 and backend/app/tickets.py:269,294 | [Flask supplies HEAD for GET routes](https://flask.palletsprojects.com/en/stable/quickstart/#http-methods). Five handlers treated everything except GET as a write. HEAD could enter mutations without normal write protections or closed-ticket checks. Authentication still applied. | Explicitly route HEAD through the same read branches as GET. Keep POST and PATCH checks. | Fixed. Five authenticated HEAD regression checks passed on SQLite. |
| API-01 | Medium | backend/app/admin.py:85 | Saving an unchanged account revoked all sessions and wrote a misleading change event. | Return early after validating the requested state. Preserve revocation for actual changes. | Fixed. Session continuity and deactivation tested. |
| API-02 | Medium | backend/app/common.py:62 | Parsed dates accepted unpadded components but the range check compared strings. It could reject a valid range or accept reversed dates. | Compare parsed dates for both reports and audit filters. | Fixed. Both directions tested. |
| API-03 | Medium | backend/app/common.py:16 | JSON can decode lone surrogates that fail later during hashing or SQL encoding, causing server errors. | Reject unencodable text at field validation. | Fixed. Invalid category text returned 400. |
| DB-01 | Medium | backend/app/tickets.py:62 and backend/app/reports.py:60,93 | Ticket serialization looked up requester, assignee and category per row. Query counts grew with results. | Eagerly load read-only relationships for lists, recent tickets and exports. Batch export iteration. | Fixed for these paths. Functional checks passed. MariaDB timing unmeasured. |
| UI-01 | Low | frontend/src/pages.tsx:10 | Every chart bar recomputed the full maximum, producing quadratic work. | Compute one maximum per chart. | Fixed. Type checked. |
| UI-02 | Low | frontend/src/ui.tsx:4, frontend/src/tickets.tsx:37 and frontend/src/pages.tsx:14 | Duplicate form casts bypassed type checks. Whitespace searches and overlong ticket searches could trigger validation failures. | Share a typed filter serializer, trim text and mirror the 150 character ticket limit. | Fixed. TypeScript and a jsdom trim and URL encoding check passed. |
| UI-03 | Low | frontend/src/api.ts:3 | Unassigned tickets and unresolved tickets can return null where types promised strings. | Declare nullable fields. | Fixed. Strict TypeScript passed. |
| OPS-01 | Low | backend/setup_local.py:122 | Provisioning launched an extra seed process and repeated database reads. | Seed once during setup. Keep repeatability checks in the test fixture. | Fixed. README updated. |
| OPS-02 | Low | backend/requirements.txt:1–10 and backend/start_local.py:93 | Ranged installs can change the Python environment across setup runs. Pytest is installed with the application. | Produce tested constraints and separate test tools when preparing a deployment build. Keep local verification working. | Open. No dependency removed. |

## Potential risks and remaining work

| ID | Severity | File and line | Cause and possible impact | Recommended solution | Status |
|---|---|---|---|---|---|
| SEC-02 | High | backend/requirements.txt:1 and frontend/package-lock.json:6 | Advisory coverage is incomplete. Reachable dependencies may contain known vulnerabilities. | Audit the resolved Python environment and npm lockfile with registry access, review advisories and retest updates. | Unknown. No specific vulnerable package confirmed. |
| SEC-03 | Medium | backend/app/storage.py:35 and backend/app/tickets.py:286 | Parsing files while holding a ticket lock can consume resources and delay other writes. Format validation cannot certify file safety. | Keep current limits. Before wider exposure evaluate parser resource limits and scanning, and validate before locking with a final locked authorization and count check. | Open risk. |
| SEC-04 | Medium | frontend/src/api.ts:5,15 and backend/app/auth.py:80 | Refresh coordination is per browser tab. Concurrent rotation can trigger reuse detection and end a legitimate session. | Test concurrent tabs and coordinate refresh across tabs if reproduced. Preserve reuse detection. | Unverified. |
| DB-02 | Medium | backend/app/reports.py:13,78 and backend/app/common.py:129 | Summaries iterate all matching tickets, CSV output stays in memory and activity lists can look up names per row. | Measure representative loads, then consider SQL aggregation, streamed CSV and batched name loading. | Open scaling risk. |
| DB-03 | Low | backend/app/models.py:83–86,135,146 and backend/migrations/versions/0001_initial.py:75–86 | Single FK indexes overlap composite prefixes. Audit.safe_details has no current writer. Extra indexes could increase write cost. | Compare actual indexes and query plans before proposing any migration. Keep the frozen migration independent. | Retained. No proven missing index or redundant table. |
| DB-04 | Medium | backend/app/models.py:150 and backend/app/auth.py:90 | Expired and revoked sessions can accumulate. | Define retention and approve a cleanup strategy before deleting records. | Open. No cleanup performed. |
| OPS-03 | Medium | backend/app/__init__.py:66,152,160 and backend/app/common.py:10 | Readiness checks connectivity only. Files are local and rate limits and metrics are process-local. Multiple replicas could see different files and counters. | Before scaling, verify expected schema, plan shared private storage, shared limits and internal metrics collection. Keep liveness independent. | Future work. |
| OPS-04 | Medium | backend/app/__init__.py:41–59 and backend/setup_local.py:82 | Local provisioning assumes loopback XAMPP and localhost grants. Remote DB TLS verification is not configured here. | For RDS validate CA and hostname, engine compatibility, collation, UTC, privileges, pooling and restores using a separate environment. | Future work. |
| OPS-05 | Informational | backend/manage_local.py:92 and backend/start_local.py:198 | Local development servers and process termination offer limited request draining. Request logs have JSON messages inside the default log format. | Later test graceful shutdown under load and configure a JSON log formatter. Preserve request IDs and avoid sensitive fields. | Deferred. |
| UI-04 | Low | frontend/src/style.css:18 and frontend/src/pages.tsx:37 | Long account text can overflow narrow layouts. User search requests a new list on every keystroke. | Allow wrapping and shrinking. Check phone widths and measure search traffic before adding debounce. | CSS adjusted. Browser verification pending. |

## Simplification decisions

- Kept the current folders and all working features. No verified unused direct dependency, component or public API warranted removal. React, Router, Tailwind, Vite, tests, migrations, image and PDF validation have active consumers. Blueprint imports register routes. The frozen migration deliberately repeats model definitions.
- Kept `opsdesk.cmd` for PowerShell daily management, `opsdesk` for WSL interop, `Start-OpsDesk.cmd` for setup and foreground use, and `Verify-OpsDesk.cmd` for isolated verification. Daily startup remains `.\opsdesk.cmd start`. No changes to existing credentials, grants, database, uploads or infrastructure.
- Model and migration definitions agree on foreign keys, unique keys, ticket checks and planned indexes. Live duplicates, drift, orphan files, query plans and restart persistence require separate verification. No live SQL ran. Never use downgrade or the reset fixture on application data.

## Verification

| Check | Result |
|---|---|
| Workspace pytest with setup, manager, launcher and CSV cases | 16 passed. Mocked launcher and setup tests do not start Windows services. |
| Temporary backend copy | 18 passed including the same 16. Replaced the database fixture with in-memory SQLite and omitted the fresh-process probe and recovery drill. Ran migration, repeated seed, role boundaries, workflow, comments, uploads, reports, revocation, health, logging and new regressions. Used system Linux Pillow alongside available Python packages. This cannot verify MariaDB locks or dialect behavior. |
| TypeScript with strict configuration, no emit, unused locals and parameters | Passed. |
| node tests/render.mjs | 6 passed, including escaping, login, empty state and input limits. |
| npm test and npm run build | Blocked at startup by missing Linux Rolldown native binding in the Windows dependency tree. TypeScript stage passed. A temporary offline npm install lacked cached packages. Existing installation preserved. |
| npm audit | Registry DNS failure. Python advisory scan unavailable. |
| PowerShell, XAMPP and Playwright | Not run. The full verifier resets test tables and the recovery drill creates and drops a schema. No database reset authorized. |

Prioritize dependency verification and a Windows build. Then validate the full workflow and recovery only on an explicitly disposable database with approval. Keep the local architecture until those checks pass.
