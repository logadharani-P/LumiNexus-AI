# Luminexus AI agent security report

Status: implemented and covered by backend security/phase-4 tests with mocked Gemini. Live Gemini and SMTP are not configured in this environment, so live model/provider behavior and real email delivery are not verified.

## 1. Security objectives

- Ensure only authenticated users of the correct role can use the agent and its tools.
- Ensure the model cannot authorize, escalate, read another user's data or mutate state beyond the authenticated user's ownership.
- Require explicit human confirmation for consequential municipal verification and leave decisions, and for leave-email sending.
- Keep an audit trail of attempted and completed tool actions, including forbidden attempts.
- Prevent prompt/model output from becoming an authorization or code-execution mechanism.
- Avoid claiming actions (verification, approval, email delivery) that did not happen.

## 2. Actors and trust boundaries

- **Citizen**: own complaints/tasks; limited read/register tools.
- **Employee**: own assignments/tasks/leave; limited work tools.
- **Municipal official**: administrative tools, verification, reassignment, status updates, analytics, leave decisions.
- **LLM/tool layer**: untrusted model output treated as a request, never as an authorization decision.
- **Backend/tool registry**: trusted enforcement boundary.
- **Database/uploads**: trusted persistence, subject to ownership/scope checks and upload validation.

The primary boundary is the server-side role matrix plus per-record ownership checks. The model's role-filtered declarations are a convenience/UX boundary, not the only control.

## 3. Controls by layer

### 3.1 Authentication and sessions

- JWT bearer auth via HTTPBearer; tokens carry subject and `type: access`; expired/invalid tokens and inactive users are rejected (401).
- JWT secret/algorithm are configuration values. The demo config has a default development secret; production must inject a strong secret and rotate it.
- The frontend stores the JWT in `localStorage`. This is convenient for the demo but exposes the token to XSS; production should prefer `HttpOnly`, `Secure`, `SameSite` cookies and a strict CSP.
- CORS is configurable; the demo default is permissive (`*`) with credentials disabled. Production must enumerate origins.

### 3.2 Role and tool exposure

- `ROLE_TOOL_PERMISSIONS` defines allowed roles per tool. `allowed_tool_declarations(role)` sends the model only allowed declarations.
- `execute_tool` calls `_authorize_tool` again before invoking any handler. A model or caller that somehow presents a disallowed tool receives `forbidden: true`, is recorded, and causes no mutation.
- Unknown tools/arguments and wrong argument types/enums/lengths are rejected by `validate_tool_args` before execution. Unknown arguments are rejected.
- The model cannot run SQL, arbitrary code, arbitrary URLs or arbitrary file paths. Image-assessment paths must start with `/uploads/`; uploads are stored under a generated UUID filename.

### 3.3 Ownership and data scope

- `_employee_can_access_task`: employees only on their own pending/accepted assignment or assigned user.
- `_complaint_can_access`: municipal all; citizen own complaint; employee only complaints on tasks assigned to them.
- `resolve_task` and `get_complaint_status` enforce the same scope; foreign records return forbidden errors without mutating.
- `get_employee_records` returns an employee only their own profile; municipal users get the employee list.
- `send_leave_email`/`preview_leave_email` require the leave request to belong to the caller.
- Conversation access is owner-or-admin; foreign conversation IDs are denied, and chat resolves conversations through the user-scoped lookup.
- Tool execution records and conversation state are scoped by conversation/user; pending approvals carry user/conversation/turn constraints.

### 3.4 Confirmation and approval boundaries

| Action | Gate |
|---|---|
| Verification approval/rejection (`propose_verification` + `confirm_verification`; legacy `verify_maintenance_record`) | Municipal; proposal in an earlier turn; explicit approve/reject in a later message; same-turn proposal/confirmation rejected; evidence required. |
| Leave decision (`propose_leave_decision` + `confirm_leave_decision`) | Municipal; pending proposal; explicit decision in a later message; leave must still be pending. |
| Leave email send (`send_leave_email`) | Employee; pending `leave_email` draft/proposal from an earlier turn or the explicit direct HTTP action; explicit send confirmation; own leave only. SMTP disabled yields `skipped`, not sent. |
| Complaint registration, assignment, rejection, reassignment, progress, evidence, status updates | No separate model confirmation gate, but role/ownership/validation/audit controls apply; employee actions require an active own assignment, and municipal assignment/reassignment enforces the 3-attempt escalation limit. |

The approval flag and decision are parsed server-side from the user's message (regexes for confirm/approve/reject/send/yes/ok). The model cannot set them. The frontend's confirmation card sends an explicit sentence such as "confirm approve the verification for TASK-...".

**Limitation:** confirmation detection is heuristic text parsing. Negated or incidental phrasing (for example a message containing "approve" in a rejection context) could be misread; production should use a structured confirmation token/UI state bound to the pending proposal rather than free-text regexes. The UI card reduces this risk for normal users.

### 3.5 Data authenticity and verification policy

- Demo assets are labelled (`is_demo`) and unverified assets are disclosed by the agent prompts.
- A completion photograph is recorded as evidence but is not proof; municipal verification is required. Automatic municipal verification is not implemented.
- Gemini vision output is advisory only (`assess_repair_image`); it cannot approve a task.
- The server does not let the model choose a verification decision or bypass the proposal/confirmation flow.
- Seeded/demo data is clearly labelled; synthetic Pudukkottai rows are not presented as official.

### 3.6 Audit, telemetry and redaction

- `audit_logs` records actor, action, entity type/id, JSON details and IP for consequential actions (assignment, rejection/reassignment, leave decisions, verification, status changes, etc.).
- `agent_tool_executions` records every tool attempt with conversation, tool name, redacted arguments, status (`running`/`success`/`error`/`forbidden`), bounded result summary, bounded error message and timestamps.
- `_redact_arguments` replaces values whose keys contain password/token/secret/api_key/authorization/credential hints with `[redacted]`; it is recursive and JSON-safe.
- Result summaries are whitelisted to selected fields and capped (2000 chars); errors are capped (500 chars) to limit data leakage.
- Tool execution rows are committed through short-lived sessions so audit records survive request rollbacks; the domain transaction can still roll back the actual mutation while the attempt remains visible.
- Logs do not include the Gemini API key or SMTP password. Tool arguments are redacted before storage.

### 3.7 Uploads and email

- Uploads accept only JPEG/PNG/WebP content types, enforce a size limit (default 8 MB), reject empty files, and store generated UUID filenames. The declared content type is used; magic-byte validation/re-encoding is not implemented, so a spoofed content type remains a residual risk.
- Email sending is explicit and gated; SMTP is disabled by default. The mail service records `skipped` and the tool/UI explicitly state that no delivery occurred. No email is claimed when it was not sent.
- Leave drafts are stored as email records; sending updates the leave/email status and audits.

### 3.8 Frontend and configuration

- No API secrets are placed in the frontend; the Gemini key and SMTP credentials are server-side.
- Typecheck and production build pass. The bundle is large (Leaflet/React) but functional.
- Demo credentials are documented for the demo environment; they must be rotated/removed in any deployment with real users.
- The chat client ignores client-supplied `history` and uses server-side conversation state, preventing history injection/forgery across turns.

## 4. Security tests

- `backend/tests/test_agent_security.py` (5): citizen cannot use administrative tools; employee cannot use administrative tools or foreign records; municipal can use administrative tools; employee cannot assess/modify foreign tasks; forbidden tool calls do not mutate.
- `backend/tests/test_agent_phase4.py` (14): persistence/tool executions, conversation ownership/admin access, fallback cross-turn state, Gemini multistep tool execution/persistence, transient retry, repetition limit, role schema/argument validation, verification two-step and same-turn rejection, a regression test that the legacy verify handler binds the authenticated municipal user, leave-email confirmation with SMTP-skipped result, leave-decision two-step, reassignment limit, and no-eligible-employee escalation.
- Full backend suite: **34 passed** (including original API/Phase 3 tests).
- Browser E2E: agent checks **12/12** (tool activity, fallback badge, registration/LUM code, history persistence after reload, municipal verification proposal/confirmation, employee leave draft/send confirmation, SMTP skipped with no false delivery claim). Original application E2E: **22/22** on a clean seeded database.

## 5. Residual risks and hardening recommendations

1. **Default JWT secret and permissive CORS in demo configuration.** Replace with strong injected secrets and explicit production origins; rotate secrets; use HTTPS.
2. **JWT in `localStorage`.** Move to `HttpOnly`/`Secure`/`SameSite` cookies, add CSP and CSRF protection if cookie-based auth is used; reduce XSS impact.
3. **Confirmation parsing is regex-based.** Replace with a structured pending-approval token/UI state bound to proposal ID, user, conversation and turn; reject ambiguous/negated phrasing explicitly.
4. **No application-layer rate limiting/lockout or abuse quotas.** Put the API behind a gateway with rate limits, authentication throttling and monitoring; add per-user/conversation tool-call quotas beyond the agent loop caps.
5. **No conversation/tool-execution retention/TTL or encryption at rest.** Add retention policies, access controls and disk/database encryption; message content may include personal data.
6. **Upload content-type only.** Add magic-byte detection, re-encode images, serve uploads with safe headers, and consider virus scanning.
7. **Live Gemini unverified.** Validate prompt-injection resistance, output handling and provider safeguards with a real key; keep tool/permission enforcement server-side regardless of model behavior.
8. **SMTP disabled.** Configure a monitored mail provider/relay in production, validate bounces/failures, and ensure `skipped`/`failed` are never presented as delivered.
9. **SQLite demo database.** Use a production database with backups, migrations, transactions and connection management; the demo uses SQLite.
10. **Dependency advisories.** `npm audit` reports advisories (2 moderate, 1 high, 1 critical) that were not patched; remediate and rerun build/tests.
11. **Demo credentials/seed data.** Rotate or disable demo users in production; keep demo data clearly labelled.
12. **Full i18n not implemented.** Tamil handling is partial; a complete i18n plan should include localization, RTL and translation review.
13. **Tool error text.** Bounded errors may reach the model/UI; production should avoid exposing internal stack/database details and log details server-side only.

## 6. Key files

- `backend/app/tools/tools.py` (role matrix, authorization, ownership, approvals, execution records, redaction)
- `backend/app/api/ai.py` (role/conversation checks, server-side confirmation parsing, persistence)
- `backend/app/agents/gemini_agent.py`, `fallback_agent.py` (prompts, loops, safe outputs)
- `backend/app/services/audit.py`, `backend/app/models/models.py` (`AuditLog`, agent tables)
- `backend/app/services/uploads.py` (type/size/name validation)
- `backend/app/api/deps.py`, `backend/app/core/security.py`, `backend/app/core/config.py` (auth/JWT/config)
- `frontend/src/api/client.ts` (Bearer token transport), `frontend/src/components/AIAssistant.tsx` (confirmation UI/labels)
