# Phase 4 implementation report — AI agents, approvals and persistence

Status: implemented and verified. Backend suite **34 passed**; agent browser E2E **12/12**; original browser E2E **22/22** on a clean seeded database; frontend typecheck and production build pass. Live Gemini and SMTP are not configured in this environment, so those external paths are documented as unverified/unavailable rather than claimed as working.

## 1. Scope

Phase 4 adds a role-aware, tool-using AI agent with persistent conversations, human-in-the-loop approvals for verification and leave decisions, a two-step leave-email flow, assignment limits/escalation, security boundaries, observability/tool execution records, and the corresponding UI and documentation.

The phase deliberately keeps the LLM subordinate to server controls: the model selects fixed tools and arguments; the backend authorizes, validates, executes, audits and persists.

## 2. Backend tools and agent behavior

- 27 fixed tools across citizen, employee and municipal roles. Role-filtered declarations are sent to Gemini; `execute_tool` re-authorizes every call server-side.
- Argument validation covers required fields, types (including boolean/number distinctions), enums, string lengths, array items and unknown arguments.
- Ownership helpers enforce employee/task/complaint/leave scope. Foreign records are forbidden and do not mutate.
- Consequential flows use proposals plus confirmations in separate turns:
  - verification: `propose_verification` → `confirm_verification` (legacy `verify_maintenance_record` is also gated);
  - leave decision: `propose_leave_decision` → `confirm_leave_decision`;
  - leave email: `create_leave_request`/`preview_leave_email` set a pending `leave_email` approval; `send_leave_email` requires explicit confirmation (or the explicit direct employee HTTP action). SMTP disabled yields `skipped` and an explicit no-delivery message.
- Assignment: proximity/skills/workload scoring, rejection reasons ≥10 characters, exclusion of prior rejecters, maximum 3 automatic reassignments, then escalation to municipal review with no further automatic assignment.
- Audit and observability: `audit_logs` for consequential actions; `agent_tool_executions` for every attempt (running/success/error/forbidden), with redacted arguments, bounded result/error summaries and timestamps. Execution records are committed independently so attempts survive request rollbacks.
- Gemini agent: role-specific prompts, tool declarations per role, bounded rounds/tool calls, 30-second timeout, 2 retries with exponential backoff for transient errors, invalid-argument feedback, repetition guard (third identical call stops), safe final text, and optional advisory vision assessment that never replaces municipal verification.
- Fallback agent: deterministic but tool-driven, using the same handlers/database; supports citizen/employee/municipal flows, pending locations, leave drafts/confirmation and verification/leave-decision proposals. The UI labels fallback mode clearly.

## 3. Persistence, approvals and API

Migration `backend/alembic/versions/p4agent_conversations01.py` (down revision `p3pudukkottai01`) creates:

- `agent_conversations`: owner/role/title/status/client key/turn count/JSON state/timestamps; unique `(user_id, client_key)`; index `(user_id, updated_at)`.
- `agent_messages`: role, content, JSON metadata (mode/tool names/pending/error), timestamp; cascade delete.
- `agent_tool_executions`: tool name, redacted arguments, status, bounded summary/error, start/end, conversation; cascade delete; indexes on conversation and `(conversation, started_at)`.

`app/services/agent_conversations.py` owns creation/lookup, owner-or-admin access, message history/detail, execution queries and state updates. `app/api/ai.py` implements:

- `POST /api/ai/chat`: role check, conversation resolution (preferred `conversation_id`, legacy `session_id` client key), server-side history (client `history` ignored), user-message append, confirmation parsing, `ToolContext` with pending approval/turn/confirmed decision, agent execution, assistant-message/state persistence, execution queries since the turn, reference extraction, and error persistence with a safe reply.
- `GET /api/ai/status`: Gemini configuration/model/mode, persistence, SMTP/verification mode and tool limits.
- `GET/POST /api/ai/conversations`: owner-scoped listing/creation (admins see all in listing).
- `GET /api/ai/conversations/{id}`: owner-or-admin detail with messages and executions, otherwise 404.

Pending approvals live in the conversation JSON state and are scoped by user, conversation and created turn. Same-turn proposal/confirmation is rejected; proposals are inert. Direct employee HTTP actions (for example leave send) use `ToolContext(direct_action=True, user_confirmed=True)` with explicit ownership checks; they are user actions, not model-initiated approvals.

## 4. Frontend

- `frontend/src/components/AIAssistant.tsx` was rewritten for server-side persistence: loads `/ai/status` and `/ai/conversations`, restores the per-role conversation from `localStorage` key `luminexus_ai_conversation:<role>`, supports new chat/history, sends `conversation_id`, renders tool activity in collapsible blocks, shows a fallback badge, renders a confirmation card (approve/reject/send), handles running/error/Retry, and avoids false delivery/verification claims.
- `frontend/src/types.ts` extends the chat types with `ToolExecution`, `PendingApproval`, conversation/summary/detail and agent status models.
- `frontend/src/pages/citizen/Dashboard.tsx` no longer renders a duplicate `AIAssistant`.
- `npm run typecheck` passes; `npm run build` passes (main chunk 641 kB gzip 193 kB, with the existing >500 kB chunk warning).

## 5. Verification

Commands and results:

- `python -m pytest -q` in `backend`: **34 passed** (14 phase-4 agent tests, 5 agent-security tests, 10 API tests, 5 Phase 3 tests).
- `npm run typecheck`: pass.
- `npm run build`: pass (chunk-size warning only).
- `alembic check`: no new upgrade operations detected (pre-existing SQLite foreign-key cycle warning only).
- Migration `p4agent_conversations01` upgrade/downgrade/upgrade was verified on a development database during Phase 4.
- Clean-database E2E: original 22/22 passed (complaint flow, assignment/rejection/reassignment, evidence, municipal verification, leave, dashboard/map/search/responsive, console/failed-request checks). Agent E2E 12/12 passed (tool activity/fallback badge, citizen registration/tool execution/history persistence, municipal verification proposal/confirmation, employee leave draft/send confirmation, SMTP skipped with no false delivery claim).

Final review correction: the legacy `verify_maintenance_record` handler referenced an undefined `official` variable. It was changed to bind the authenticated municipal user (`official = _require_municipal(ctx)`), and the full suite was re-run: **34 passed**, including a regression test for the legacy handler. The normal agent path already used `propose_verification`/`confirm_verification`.

## 6. Limitations and notes

- No `GEMINI_API_KEY`: live Gemini is unverified; tests mock the client and the verified runtime is the labelled fallback.
- No SMTP: leave emails are recorded `skipped`/draft; the UI and tool responses explicitly avoid claiming delivery.
- No real Pudukkottai registry dataset (the public source checked returned 404 and the tender is layer creation, not a data release); demo/synthetic data is labelled and not presented as official.
- `npm audit` reports unfixed dependency advisories (2 moderate, 1 high, 1 critical).
- The main production bundle is large (Leaflet/React); code splitting is a future optimization.
- Full i18n is not implemented; Tamil handling is partial in some fallback flows and prompts.
- No application-layer rate limiting/lockout, conversation retention/TTL, or production secret/CORS hardening is included; see the security report for residual risks and recommendations.
- SQLite is used for the demo; production needs a configured database, backups and migration/operational strategy.

## 7. Files

- Backend tools/agents: `backend/app/tools/tools.py`, `backend/app/agents/gemini_agent.py`, `fallback_agent.py`, `state.py`, `backend/app/agents/__init__.py`.
- Persistence/API: `backend/app/services/agent_conversations.py`, `backend/app/api/ai.py`, `backend/app/models/models.py`, `backend/app/schemas/schemas.py`, `backend/app/core/config.py`, migration `p4agent_conversations01.py`.
- Workflow/assignment: `backend/app/services/workflow.py` (circular task reference fix), `backend/app/services/assignment.py` (3-attempt limit/escalation), `backend/app/api/employee.py` (direct leave action).
- Tests: `backend/tests/test_agent_phase4.py`, `test_agent_security.py`, plus existing `test_api.py`/`test_phase3.py`.
- Frontend: `frontend/src/components/AIAssistant.tsx`, `frontend/src/types.ts`, `frontend/src/pages/citizen/Dashboard.tsx`.
- Docs: `docs/AI_AGENT_ARCHITECTURE.md`, `docs/AGENT_TOOL_CATALOG.md`, `docs/AGENT_SECURITY_REPORT.md`, this report, plus `docs/PHASE3_IMPLEMENTATION_REPORT.md`.
