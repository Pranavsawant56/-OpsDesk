# Local API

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

Direct Flask endpoints include GET /health/live, /health/ready and development loopback /metrics. Metrics count requests, errors and cumulative seconds per process. Logs include request ID, endpoint, status and elapsed seconds. The local rate limiter is process-local.
