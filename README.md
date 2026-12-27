# Luminexus AI

An AI-assisted streetlight management platform for municipal operations. Citizens report
faults in natural language (including Tamil), the system matches the report to a registered
streetlight, assigns the nearest suitable maintenance employee, and requires municipal
verification before a repair is marked complete.

The backend is a FastAPI + SQLAlchemy service with a Gemini function-calling agent and a
deterministic fallback orchestrator. The frontend is a React + TypeScript single-page app
with a citizen portal, employee portal, and municipal command dashboard.

> Demo data is seeded on first run and is labelled as such in the UI. This is a hackathon
> demonstration, not a production deployment.

---

## Features

### Citizen portal
- Register / log in, report a streetlight fault with a description, category, optional
  photo, and GPS coordinates or a landmark/area.
- Natural-language AI chat with the "Luminexus assistant" that identifies the nearest
  streetlight, checks duplicates, registers the complaint, and explains the assignment.
- Tamil language support (input detected automatically, replies in Tamil when detected).
- Complaint status tracking with task code, assigned employee, and timeline.
- Upload of complaint photos with validation (type, size, extension).

### Employee portal
- View assigned tasks with priority, streetlight location, and complaint description.
- Accept / reject an assignment. Rejection requires a reason of at least 10 characters and
  triggers automatic reassignment to another eligible employee.
- Start work, append progress notes, and complete a task by attaching an uploaded photo
  and notes. Completion enters `pending_verification`.
- Leave request workflow: create a request with an email draft, then explicitly confirm
  before it is sent to the municipality. When SMTP is not configured, the email is
  recorded as skipped rather than claimed as sent.

### Municipal dashboard
- Live analytics: streetlight inventory, fault reports over time, complaint/task status
  breakdowns, employee workload, and rejection history.
- Streetlight map with filters (status, ward, search) and details.
- Complaint queue with assignment and duplicate handling.
- Task verification queue: approve or reject completion evidence. A photograph is never
  treated as proof on its own; municipal verification is mandatory.
- Reassignment and escalation after repeated rejections (maximum 3 reassignments).
- Employee roster, leave decisions, audit log, and analytics via the AI assistant.

### AI agent layer
- Gemini function calling with 21 audited tools when `GEMINI_API_KEY` is configured.
- Deterministic fallback orchestrator when the key is absent or the model call fails; it
  still performs the same real database operations and labels responses as `fallback`.
- Tool schemas are restricted to the domain. The model cannot execute SQL or arbitrary
  code, and every tool validates the caller's role.

---

## Architecture

```
backend/
  app/
    core/config.py        pydantic settings (.env)
    core/security.py      PBKDF2 password hashing, JWT issuance
    database/             engine, session, Base, seed data
    models/models.py      entities and enums
    schemas/schemas.py    request/response models
    services/             assignment, workflow, serializers, analytics, audit,
                          notifications, email, uploads
    tools/tools.py        audited tool handlers + Gemini declarations
    agents/               Gemini agent, fallback agent, session state
    api/                  auth, citizen, employee, municipal, uploads, ai
  tests/                  pytest suite (isolated SQLite per test)
  alembic/                migrations
frontend/
  src/                    React + TypeScript SPA
```

Key design decisions:
- **Verification is mandatory.** Completion evidence is stored but the streetlight is not
  marked repaired until a municipal official approves it.
- **Proximity + eligibility.** Employees are ranked by distance to the streetlight, with
  workload and rejection history considered.
- **No attendance tracking.** The system tracks maintenance assignments only.
- **Email is optional.** Without SMTP configuration, leave email sends are recorded as
  `skipped` and the UI says so.
- **Demo mode.** Without a Gemini key the app runs in fallback mode, still using real tools.

---

## Quick start

### Backend

Requires Python 3.11+ (tested with 3.12) and pip.

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate        # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt

copy .env.example .env          # Windows; use "Copy-Item .env.example .env" otherwise
# optional: set GEMINI_API_KEY for Gemini function calling
# optional: configure SMTP for real leave emails

alembic upgrade head            # create the schema from migrations
uvicorn app.main:app --reload --port 8000
```

On Windows PowerShell, `copy` works; `&&` is not supported, so run commands separately.

API: http://localhost:8000/api/health
Swagger: http://localhost:8000/docs

If you prefer to skip Alembic, the app's lifespan creates tables with `create_all` and seeds
demo data automatically. Migrations are recommended for any persistent deployment.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and choose a role. The dev server proxies `/api` to
http://localhost:8000.

### Tests

```bash
cd backend
python -m pytest -q
```

The suite creates an isolated SQLite database per test, seeds demo data, and exercises
auth, complaints, assignment/reassignment, evidence upload, municipal verification, leave
requests, analytics/audit, and both AI chat paths.

---

## Demo accounts

Default demo password: `Demo@1234` (override with `DEMO_PASSWORD` before seeding; existing
databases keep their hashes).

| Role | Email |
| --- | --- |
| Citizen | `citizen@luminexus.demo` |
| Maintenance employee | `employee.arun@luminexus.demo` |
| Maintenance employee | `employee.meena@luminexus.demo` |
| Maintenance employee | `employee.kumar@luminexus.demo` |
| Municipal officer | `officer@luminexus.gov.in` |

Demo streetlight IDs: `SL-101` … `SL-118`. Demo task codes: `TASK-1001` … `TASK-1005`.

---

## API overview

All routes are under `/api` and require a Bearer JWT except `/auth/register` and `/auth/login`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Register a citizen |
| POST | `/auth/login` | Obtain a token |
| GET | `/auth/me` | Current profile |
| GET | `/complaints/mine` | Citizen's complaints |
| POST | `/complaints` | Create a complaint |
| GET | `/complaints/{id}` | Complaint detail/history |
| GET | `/employee/tasks/mine` | Employee's assigned tasks |
| POST | `/employee/tasks/{id}/accept` | Accept assignment |
| POST | `/employee/tasks/{id}/reject` | Reject with reason |
| POST | `/employee/tasks/{id}/start` | Start work |
| POST | `/employee/tasks/{id}/complete` | Complete with evidence |
| POST | `/employee/leave` | Create leave request (draft email) |
| POST | `/employee/leave/{id}/send` | Send after confirmation |
| GET | `/municipal/streetlights` | Streetlight inventory/filter |
| GET | `/municipal/complaints` | Complaint queue |
| POST | `/municipal/tasks/{id}/verify` | Approve/reject completion |
| POST | `/municipal/tasks/{id}/reassign` | Reassign a task |
| GET | `/municipal/employees` | Roster/workload |
| GET | `/municipal/leave` | Leave requests |
| POST | `/municipal/leave/{id}/decision` | Approve/reject leave |
| GET | `/municipal/analytics` | Dashboard analytics |
| GET | `/municipal/audit-logs` | Audit trail |
| POST | `/ai/chat` | Role-scoped AI assistant (tool use, persistent history) |
| GET | `/ai/status` | Agent mode, configuration and tool limits |
| GET | `/ai/conversations` | List chat conversations |
| POST | `/ai/conversations` | Create a chat conversation |
| GET | `/ai/conversations/{id}` | Conversation messages and tool executions |
| POST | `/uploads` | Upload a photo |

Interactive details are available at `/docs`.

---

## Configuration

Copy `.env.example` to `.env` and adjust. Important variables:

- `GEMINI_API_KEY` — enables Gemini function calling. Without it the app uses fallback mode.
- `DATABASE_URL` — SQLite by default; PostgreSQL is supported if the driver is installed.
- `JWT_SECRET` — change in any real deployment.
- `SMTP_ENABLED`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` —
  leave disabled to record emails as skipped.
- `UPLOAD_DIR`, `MAX_UPLOAD_MB` — local upload storage and limit.
- `DEMO_SEED` — set `false` to avoid demo data on a persistent database.
- `CORS_ORIGINS` — comma-separated allowed origins.

Never commit real API keys or SMTP credentials.

---

## Security and limitations

- Passwords use PBKDF2-HMAC-SHA256 with a per-user salt; tokens are HS256 JWTs.
- Role checks are enforced both in routes and inside every tool handler.
- Uploads are restricted by extension/size and served from a dedicated directory.
- This demo uses SQLite and a single process; production needs a managed database, TLS,
  rate limiting, persistent object storage, and a real email provider.
- The AI assistant is advisory for operational guidance; all consequential actions require
  the appropriate role and, where specified, explicit user confirmation.
- The fallback mode is deterministic, not a claim of LLM behavior.

---

## Documentation

- `docs/AI_AGENT_ARCHITECTURE.md` — agent loop, tools, persistence and API flow.
- `docs/PHASE4_IMPLEMENTATION_REPORT.md` — Phase 4 implementation and verification results.
- `docs/AGENT_SECURITY_REPORT.md` — permissions, ownership, approval gates, audit and residual risks.
- `docs/AGENT_TOOL_CATALOG.md` — catalog of all 27 tools, roles, arguments and confirmation rules.
- `docs/PHASE3_IMPLEMENTATION_REPORT.md` — Pudukkottai import/provenance/verification.
- `PHASE1_AUDIT_REPORT.md` and `BROWSER_TEST_REPORT.md` — earlier audit and browser-test results.

---

## Troubleshooting

- **Fallback mode shown** — no `GEMINI_API_KEY`; this is expected in the demo.
- **Emails show as skipped** — SMTP is not configured. The leave request still exists for
  municipal review.
- **422 on chat** — ensure `agent` matches your role (`citizen`, `employee`, `municipal`).
- **Alembic errors** — run from `backend/`; the URL comes from `.env`."# LumiNexus-AI" 
