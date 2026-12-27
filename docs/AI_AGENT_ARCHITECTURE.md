# Luminexus AI agent architecture

Status: implemented and tested. Live Gemini calls are not configured in this environment, so the verified runtime path is the deterministic fallback with mocked Gemini client tests; the Gemini implementation is present and documented but not exercised against a live key.

## 1. Purpose

Luminexus AI gives each role a natural-language assistant over the same domain services and database as the rest of the application:

- citizens report streetlight faults and check complaint status;
- employees accept/reject assignments, start work, record progress, upload evidence and request leave;
- municipal officials prioritize, assign, reassign, verify, update assets, review leave and inspect analytics.

The assistant is a thin orchestration layer. It cannot invent data, bypass permissions, execute arbitrary code/SQL or authorize consequential actions. The model selects fixed tool handlers; the backend validates arguments, authorizes the authenticated user, executes the handler and records the attempt.

## 2. System context

```text
React/TS/Vite frontend
  AIAssistant (chat UI, history, tool activity, confirmation card)
        |  HTTPS/JSON, Bearer JWT
        v
FastAPI (/api/ai/chat, /api/ai/status, /api/ai/conversations...)
        |  role check, conversation resolution, confirmation parsing
        v
Agent layer
  |-- Gemini function-calling agent (google-genai) --optional--> Gemini API
  |-- deterministic fallback orchestrator (always available)
        |  fixed tool handlers + ToolContext
        v
Tool registry (role matrix, argument validation, ownership, approvals, audit)
        |  SQLAlchemy
        v
Domain services (assignment, workflow, analytics, serializers, email, notifications)
        |
        v
SQLite/PostgreSQL database, uploads, audit log, notifications, email records
```

Authentication is JWT bearer auth. Every `/api/ai/*` endpoint requires a valid, active user and enforces that the requested agent role equals the caller's role.

## 3. Request lifecycle

1. **Authenticate/authorize.** `get_current_user` validates the Bearer token, token type and active user. The chat endpoint rejects a request whose `agent` differs from the caller's role with HTTP 403.
2. **Resolve the conversation.** `POST /api/ai/chat` accepts `conversation_id` (preferred) or the legacy `session_id` as a client key. `get_or_create_conversation` loads an existing conversation owned by the user (or an admin) or creates one. The unique `(user_id, client_key)` constraint prevents duplicate client-key conversations. Cross-user conversation IDs are denied (404/403).
3. **Load server-side history.** The last 20 persisted user/assistant messages are loaded from `agent_messages`. The client-supplied `history` field is ignored; the database is the source of truth.
4. **Record the user turn.** The user message is appended with metadata `{"client": "chat"}`; the conversation title is derived from the first message; `turn_count` increments.
5. **Prepare tool context.** The conversation JSON state is loaded (it may contain a pending approval). The server parses the latest user message for confirmation intent and decision (`approve`/`reject`) with regexes. It builds a `ToolContext` carrying the user, database, conversation ID, state, current turn, `user_confirmed`, `confirmed_decision` and any pending approval. The model never supplies these flags.
6. **Run the agent.** Either the Gemini agent or the fallback orchestrator executes the turn. The response is a reply plus a list of tool traces (`name`, `args`, `result`).
7. **Persist the assistant turn.** The reply is appended with metadata (mode, tool names, pending-approval flag), the conversation state snapshot is saved, and the transaction commits. If the agent raises, a safe error reply is persisted with `status: error` and the pending state retained.
8. **Return.** The endpoint returns the reply, mode, compact tool-call list, extracted complaint/task IDs, conversation ID, tool executions recorded since the turn started, status and the pending approval (if any).

Tool executions are written through short-lived sessions bound to the same engine so the running/success/error/forbidden record and its bounded summary survive even if the main request transaction is rolled back. This keeps an audit trail of attempted actions, including forbidden attempts.

## 4. Agent modes

### 4.1 Gemini function-calling agent

`backend/app/agents/gemini_agent.py`:

- builds role-specific system prompts covering data authenticity, propose-then-confirm behavior, no email claims when SMTP is disabled, no employment decisions and Tamil replies when the user writes Tamil;
- exposes only `allowed_tool_declarations(role)` (the model never sees tools outside its role);
- sends history (last 12 messages) plus the current user turn;
- runs bounded rounds/tool-call loops (defaults: 6 rounds, 12 tool calls, 30-second HTTP timeout, 2 retries);
- validates every call against the tool schema before execution, returns invalid-argument errors to the model, and counts repeated identical calls (stopping after the third identical signature);
- executes handlers through `execute_tool`, appends model/tool-response turns, and asks for the next model response;
- uses safe final text when the loop exhausts or the model produces no final answer;
- retries transient Gemini errors (429/500/502/503/504/timeouts/rate limits) with exponential backoff; non-transient errors propagate to the chat layer's safe error path;
- provides an optional vision assessment for completion photos that is explicitly advisory and does not replace municipal verification.

### 4.2 Deterministic fallback

`backend/app/agents/fallback_agent.py` is used when no Gemini key is configured (or the Gemini path cannot produce a reply). It is not a hardcoded reply script: every branch resolves real data through the same tool handlers and mutates the same database. It handles:

- citizen location resolution, duplicate checks, complaint registration, status tracking and awaiting-location state;
- employee assignment accept/reject (with the 10-character reason rule), start/complete with evidence, leave creation/send and own-record summaries;
- municipal analytics, streetlight/employee lookups, verification proposals/confirmations and leave decision proposals/confirmations;
- pending state stored in the conversation state (for example `pending_leave_id`, `stage`, pending approvals) so follow-up turns work after reload/restart when persisted;
- Tamil complaint replies when Tamil text is detected, while keeping IDs unchanged.

The UI labels fallback responses clearly (`fallback`/demo), so users and operators know the path is deterministic.

## 5. Tools, approvals and state

- `execute_tool` starts an execution record, authorizes the tool against the server-side role matrix, invokes the fixed handler, finishes the record and returns a JSON-safe result. Forbidden calls are recorded with status `forbidden` and do not mutate data. Handler exceptions are converted to error results and roll back the request transaction.
- Arguments are validated against the tool declaration before execution: required fields, types (including boolean/number distinctions), enums, string min/max lengths, array item types and unknown-argument rejection.
- Approval flows use a pending approval stored in the conversation state:
  - `propose_verification` and `propose_leave_decision` create proposals without changing domain state;
  - `confirm_verification` and `confirm_leave_decision` require the matching pending proposal ID, the same user/conversation, a proposal created in an earlier turn, and an explicit server-parsed decision; same-turn proposals are rejected;
  - `create_leave_request`/`preview_leave_email` set a pending `leave_email` approval; `send_leave_email` requires that pending approval (or the explicit direct employee action) and a later confirmation. The direct employee HTTP route uses `direct_action=True` with an explicit user-confirmed send.
  - Pending approvals are cleared on successful execution or when invalid/expired; pending state is scoped by user, conversation and turn.
- The primary verification path is propose then confirm in separate turns. The legacy `verify_maintenance_record` handler is also gated (pending proposal + confirmed decision) but is not the normal agent path.
- Consequential writes also use the audit service and notifications. Email sending is gated and, when SMTP is disabled, records `skipped` and explicitly avoids claiming delivery.

## 6. Persistence

Migration `p4agent_conversations01.py` (down revision `p3pudukkottai01`) creates:

- `agent_conversations`: id, owner user, role, title, status, client key, turn count, JSON state, timestamps. Unique constraint `(user_id, client_key)`; index `(user_id, updated_at)`. Deleting a user cascades conversations.
- `agent_messages`: id, conversation, role (`user`/`assistant`), content, JSON metadata (mode, tool names, pending flag, error flag), created timestamp. Cascades with the conversation.
- `agent_tool_executions`: id, conversation, tool name, redacted input arguments, status (`running`/`success`/`error`/`forbidden`), bounded result summary, error message, start/end timestamps. Cascades with the conversation; indexes on conversation and `(conversation, started_at)`.

The service layer (`app/services/agent_conversations.py`) provides creation/lookup, owner-or-admin access, message append/history/detail, execution queries and state updates. Conversation state is JSON and holds transient approval/pending data; it is persisted with the conversation. There is no TTL/retention job in the demo; deployments should add retention/encryption for message content and tool arguments.

## 7. API surface

All routes are under `/api/ai` and require authentication.

| Method/path | Purpose |
|---|---|
| `POST /chat` | Run one turn. Body: `agent`, `message`, optional `conversation_id`, legacy `session_id`, ignored `history`, optional `location`, optional `photo_url`. Returns reply, mode, tool-call summary, IDs, conversation ID, tool executions, status and pending approval. |
| `GET /status` | Report Gemini configuration/model/mode, persistence, SMTP state, verification mode and tool limits. |
| `GET /conversations` | List conversations (owner; admin sees all) with turn/message counts. |
| `POST /conversations` | Create a conversation with an optional title. |
| `GET /conversations/{id}` | Return conversation summary, messages and tool executions; owner or admin only, otherwise 404. |

Chat enforces `payload.agent == user.role.value`. Errors use HTTP 403/404 as appropriate; unexpected agent errors return a persisted safe reply with `status: error` rather than leaking internals.

## 8. Frontend

`frontend/src/components/AIAssistant.tsx`:

- loads `/ai/status` and `/ai/conversations`;
- restores the last conversation per role from `localStorage` key `luminexus_ai_conversation:<role>`, and starts a new conversation via `POST /ai/conversations` when needed;
- sends `conversation_id` with each message and persists server-side; legacy client history is not trusted;
- renders the chat, a history panel, a new-chat action, running/error states and Retry;
- renders per-message tool activity in a collapsible `<details>` block using `tool_executions`;
- shows a fallback badge when the response mode is `fallback`;
- renders a confirmation card for pending approvals (approve/reject/send) and disables misleading claims when SMTP is skipped;
- citizen `Dashboard.tsx` no longer renders a second duplicate assistant.

Type definitions live in `frontend/src/types.ts` (`ToolExecution`, `PendingApproval`, `ConversationSummary`, `ConversationMessage`, `ConversationDetail`, `AgentStatus`, extended `ChatResponse`/`ChatMessage`).

## 9. Configuration and failure behavior

Relevant settings (`app/core/config.py`): `gemini_api_key`, `gemini_model` (default `gemini-2.0-flash`), `gemini_timeout_seconds` (30), `gemini_max_rounds` (6), `gemini_max_tool_calls` (12), `gemini_retries` (2), `smtp_enabled`/SMTP settings, `verification_mode` (`municipal`), `max_upload_mb` (8), `demo_seed`.

Behavior:

- no key or Gemini failure after retries -> fallback mode, labelled in the response/UI;
- transient Gemini errors -> bounded exponential retries;
- repeated identical tool calls or tool-call/round limits -> stop with a safe message;
- invalid arguments/unknown tools -> error returned to the model/user, no execution;
- agent exception -> safe generic reply, persisted as an error turn, tool executions retained;
- no claim that a complaint, verification, leave decision or email occurred unless the corresponding tool result supports it;
- SMTP disabled -> leave email `skipped`, with an explicit no-delivery message.

## 10. Design decisions and constraints

- The model is never the authorization authority. Role filtering, server-side re-authorization, ownership checks and confirmation gates are backend controls.
- The model cannot run SQL/code or choose arbitrary endpoints; only declared tools with validated arguments exist.
- Proposals and confirmations are separate turns for consequential actions, reducing accidental same-turn execution.
- The fallback keeps the same tools/database so behavior is consistent when Gemini is unavailable, while being clearly labelled.
- Data authenticity: demo assets are labelled, a photo alone is not proof, and municipal verification is mandatory and never automatic.
- Full i18n is not implemented; the fallback handles Tamil replies in some complaint flows and the Gemini prompts request Tamil when detected, but a complete Tamil/Hindi i18n module remains a gap.

## 11. Key files

- `backend/app/agents/gemini_agent.py`, `fallback_agent.py`, `state.py`, `__init__.py`
- `backend/app/tools/tools.py` (handlers, role matrix, validation, execution records, approval helpers)
- `backend/app/api/ai.py` (chat/status/conversations, confirmation parsing, persistence wiring)
- `backend/app/services/agent_conversations.py`
- `backend/app/models/models.py` (`AgentConversation`, `AgentMessage`, `AgentToolExecution`)
- `backend/alembic/versions/p4agent_conversations01.py`
- `backend/app/schemas/schemas.py` (`ChatRequest`, `ChatResponse`, conversation/tool-execution schemas)
- `frontend/src/components/AIAssistant.tsx`, `frontend/src/types.ts`, `frontend/src/pages/citizen/Dashboard.tsx`
