# Luminexus AI — Phase 1: Existing Project Audit

**Date:** 2026-12-26
**Municipality (target):** Pudukkottai, Tamil Nadu
**Scope:** Read-only audit of the existing Luminexus AI repository against the Master Development and Enhancement Instructions.
**Rule followed:** No application code, schema, seed data, or configuration was modified in Phase 1. Only this report was added.

---

## 1. Phase 1 report (required format)

### Files changed
- **Application files changed: none.** The audit was read-only.
- **Added:** `PHASE1_AUDIT_REPORT.md` (this document).

### Features implemented
- None in Phase 1. The purpose was to inventory completed, incomplete, and broken functionality.

### Tests executed
- Backend: `python -m pytest -q` (10 tests).
- Frontend: `npm run build` (includes `tsc --noEmit` and Vite production build).
- Browser E2E: 22/22 passed earlier in this session on the same application code; no application changes were made after that run. (The suite lives outside the repo in the temporary E2E harness.)
- Live Gemini tool-calling: **not executed** — no `GEMINI_API_KEY` is configured (`/api/health` reports `gemini_configured: false`).

### Actual test results
| Check | Result |
|---|---|
| Backend pytest | **10 passed**, 1 unrelated anyio deprecation warning |
| Frontend production build + typecheck | **Passed** (611.41 kB JS / 186.95 kB gzip, 39.33 kB CSS / 11.75 kB gzip; one >500 kB chunk warning) |
| Browser E2E (prior run, current code) | **22/22 passed**, 0 failed, 0 console/network errors |
| Live Gemini model execution | **Not verified** (API key unavailable; fallback mode only) |
| Dataset import tests | **Not present** (no import module exists yet) |
| Tool-permission matrix tests | **Not present** (only coarse HTTP role-enforcement test) |

### Outstanding issues
See the gap register in section 4. Headline issues:
1. Demo data and map center are **Coimbatore**, not Pudukkottai; no official/imported Pudukkottai asset dataset or provenance exists.
2. **Tool-level authorization gaps** allow a citizen to call administrative tools such as `assign_maintenance_task`, `reassign_task`, `prioritize_complaint`, `get_complaint_analytics`, and `get_complaint_status` (including reading any complaint by ID).
3. No persistent conversation/tool-execution entities or module layout; Gemini is stateless (client sends history), fallback state is in-memory.
4. Frontend is a dark blue/night theme, not the required warm ivory/coffee/gold premium system; the AI orb is basic (no TTS, no idle/listening/processing/speaking/error states, no tool-feedback UI); duplicate assistant on the citizen dashboard.
5. No marker clustering; no Hindi/i18n; no settings language switch; analytics lacks provenance, ward distribution, hotspots, resolution time, and imported-vs-operational distinctions.
6. Security: default JWT secret (`change-me-in-production-...`) and `CORS_ORIGINS=*`; tool authorization gaps above.
7. Required documentation set is incomplete (`docs/` is empty; missing `DATA_SOURCES.md`, `DATA_IMPORT_REPORT.md`, `AI_AGENT_ARCHITECTURE.md`, `TEST_REPORT.md`, `DEMO_GUIDE.md`).

### Next phase
**Phase 2 — Pudukkottai data research and integration:** verify whether an official Pudukkottai/Tamil Nadu streetlight utility GIS dataset is available, document provenance/licensing/retrieval metadata, and implement the importer/validator/normalizer/GeoJSON exporter with a `DatasetImport` entity and administrative import UI. Do not fabricate records; if no official dataset is available, document the gap and keep clearly labelled demonstration records separate.

---

## 2. What exists today (working baseline)

- **Backend:** FastAPI + SQLAlchemy (SQLite by default) + Pydantic, JWT auth, PBKDF2 password hashing, role dependencies, uploads, audit logging, notifications, email drafts/skips, assignment/reassignment service, workflow service, analytics service, serializers.
- **Domain entities:** users and role profiles, streetlights, complaints, maintenance tasks, task assignments/attempts, rejection reasons, maintenance evidence, leave requests, email records, notifications, audit logs.
- **Role workflows:** citizen report/duplicate/complaint status; employee accept/reject (≥10-char reason, reassignment, escalation), start/progress, photo completion → `pending_verification`; municipal verify/approve, streetlight status updates, employee roster, leave decisions, audit, analytics.
- **AI agent:** real Gemini function calling (`google-genai` 3.12.0) with 21 tool declarations, multi-step tool loops, role-specific system prompts, tool traces, and a labelled deterministic fallback orchestrator. Vision assessment via Gemini when configured, otherwise clearly labelled fallback.
- **Frontend:** React 18 + TypeScript + Vite + Tailwind + Leaflet/react-leaflet; one login with role-based routing; citizen/employee/municipal pages; a shared chat assistant with speech-to-text (en-IN), geolocation, localStorage history, and fallback/live badges.
- **Verification model:** completion evidence never auto-proves completion; municipal verification is mandatory; reassignment has a limit and rejection history; no attendance tracking.
- **Quality baseline:** 10/10 pytest, clean typecheck/production build, 22/22 browser E2E (prior run), Alembic initial migration present.

---

## 3. Architecture and data map (current)

```
backend/app/
  api/            auth, citizen, employee, municipal, uploads, ai
  agents/         gemini_agent.py (function calling), fallback_agent.py (deterministic), state.py (in-memory)
  core/           config.py (settings), security.py (JWT/hashing)
  database/       base.py, session.py, seed.py (Coimbatore demo), 
  models/         models.py (domain entities; no dataset-import or conversation/tool-execution tables)
  schemas/        schemas.py (chat, auth, etc.)
  services/       analytics, assignment, audit, email, notifications, serializers, uploads, workflow
  tools/          tools.py (21 handlers + Gemini declarations)
  tests/          10 pytest tests (isolated SQLite)
alembic/          initial schema migration
frontend/src/
  pages/          landing, login/register, citizen (dashboard/report/complaints),
                  employee (tasks/leave), municipal (dashboard/complaints/tasks/employees/leave/audit)
  components/     AIAssistant, MapView (Leaflet), Charts, Layout, ui
  auth/           AuthContext (role/route guards)
```

Current runtime: backend `http://localhost:8000` (fallback mode, no SMTP), frontend dev `http://localhost:5173`, production preview `http://localhost:4173`. Database is the seeded SQLite file; no `.env` is present, so defaults/fallback are used.

---

## 4. Gap register (spec section → finding → severity → evidence)

| ID | Area / spec | Finding | Severity | Evidence |
|---|---|---|---|---|
| G-01 | Pudukkottai data (§2, §3) | No `backend/app/data/` module, importer, validators, normalizer, GeoJSON exporter, metadata, or `DatasetImport` entity/endpoint/UI. No CSV/XLSX/GeoJSON/SHP import path. | **Critical** | No `backend/app/data`; `models.py` has no `DatasetImport`; no import routes/UI |
| G-02 | Pudukkottai data (§2) | Demo assets, employee service areas, and municipal jurisdiction are **Coimbatore** (e.g., Saravanampatti, Peecheyy, Town Hall, Gandhipuram; "Coimbatore Corporation"), not Pudukkottai. | **Critical** | `seed.py:234-300`, `seed.py:275` |
| G-03 | Map (§3) | Map center/hardcoded coordinates are Coimbatore (`[11.0168, 76.9558]`); report placeholder says Coimbatore. Not Pudukkottai. | **High** | `MapView.tsx:51`, `Report.tsx:149` |
| G-04 | Asset schema (§2) | `Streetlight` lacks `official_asset_id`, `municipality`, `street_name`, `light_technology`, `installation_date`, `source_dataset`, `source_record_id`, `data_quality_status`, `last_verified_at`; provenance/quality fields absent. | **High** | `models.py:235-259` |
| G-05 | Data authenticity (§2) | No source/provenance/license/retrieval-date/metadata model; no duplicate detection, coordinate validation, invalid-record reporting, import summaries, or re-import protection. | **High** | Absence in models/tools/UI |
| G-06 | Dataset import UI (§2) | No administrative dataset-import interface (name, publisher, URL, counts, coverage, last import, authenticity status). | **High** | No import page/route; municipal pages are dashboard/complaints/tasks/employees/leave/audit |
| G-07 | AI permissions (§4, §10) | Tool handlers lack role/ownership checks: `register_complaint`, `assign_maintenance_task`, `reassign_task`, `prioritize_complaint`, `get_complaint_analytics`, `get_complaint_status` are callable by any authenticated role. A citizen could assign/reassign tasks, change priority, read any complaint by ID, or read municipal analytics. `get_employee_records` also exposes the employee roster to non-municipal roles. | **Critical** | `tools.py:251`, `361`, `433`, `346`, `714`, `739`, `696`; `api/ai.py:34-66` only checks agent==role |
| G-08 | Agent persistence (§4, §10) | No `AgentConversation`/`ToolExecution` entities or persistence. Gemini is stateless (client sends history); fallback state is an in-memory process dictionary. Traces are returned to the client but not stored. | **High** | `gemini_agent.py:97-145`, `state.py`, `models.py` (no such tables) |
| G-09 | Agent structure (§4) | Suggested modules (`orchestrator.py`, `prompts.py`, `tools.py`, `schemas.py`, `permissions.py`, `conversation.py`) are not used; functionality is split across `agents/`, `tools/`, and `api/ai.py`. Functionally present, but not the proposed modular layout. | **Medium** | File layout |
| G-10 | Agent tool coverage (§4) | 21 tools cover most intent, but there is no explicit `get_streetlight_details` by ID, no `classify_complaint` (priority is recomputed via `prioritize_complaint`; category comes from input), no explicit `notify_municipal_authority` tool (notifications are internal), and `find_nearby_available_employee` returns one candidate rather than a list. | **Medium** | `tools.py:792-1000` |
| G-11 | Live Gemini (§4, §13) | No `GEMINI_API_KEY`; health reports `gemini_configured: false`. Live tool-calling and Gemini vision have not been executed or verified. Fallback is fully functional and labelled. | **High (verification gap)** | `/api/health`, `.env.example`, `core/config.py` |
| G-12 | Role assistants / orb (§5-§9) | One shared `AIAssistant` is rendered globally (`App.tsx:43-47`) and again on the citizen dashboard (`citizen/Dashboard.tsx:174`) → duplicate orb. There are not separate citizen/employee/municipal assistant interfaces. The orb is a pulsing ring + chat, not the specified idle/listening/processing/speaking/error states; no text-to-speech; STT is en-IN only; no tool-execution feedback in the UI. | **High** | `App.tsx`, `AIAssistant.tsx:89-113,134-227` |
| G-13 | Visual design (§8) | Current system is dark navy/blue with amber accents (`tailwind.config.js` brand blue/night, `index.css` dark). The required warm ivory/white surfaces, deep coffee `#68452F`, espresso text, muted gold/amber, elegant typography, and premium spacious layout are not implemented. Framer Motion is used only on the landing page; no app-wide smooth-scroll/reveal system. | **High** | `tailwind.config.js`, `index.css`, `Landing.tsx:1` |
| G-14 | Map features (§3) | No marker clustering (plain `Marker`s; no clustering library/dependency). Map does not implement the specified asset search/clustering itself (the municipal dashboard has some filters). Status colours differ from spec: unverified is purple (`#a855f7`) and inactive slate, while the spec calls unverified/inactive grey. | **Medium** | `MapView.tsx:8-24,54-89`; `package.json` (no clustering library) |
| G-15 | Localization (§11) | English/Tamil only (register/report selects; Tamil detection in fallback agent). No Hindi, no i18n context/translation files, no settings language switch, and dates use browser `toLocaleString` rather than explicit IST/Indian formats. | **Medium** | `Register.tsx`, `Report.tsx`, `fallback_agent.py`, `AIAssistant.tsx` |
| G-16 | Analytics (§12) | Analytics are DB-backed and filterable, but lack ward-wise complaint distribution, repeated-fault hotspots, average resolution time, imported-asset vs operational-vs-demo provenance, and clear official/operational/demo labels. | **Medium** | `analytics.py:145-172` |
| G-17 | Security (§10) | Default JWT secret is a known placeholder (`change-me-in-production-9f3a7c2e`) in `config.py`/`.env.example`; `CORS_ORIGINS` defaults to `*`; no rate limiting. Tool authorization gaps (G-07) are the main access-control risk. Upload validation and audit logging exist. | **High** | `core/config.py:20,39`, `.env.example` |
| G-18 | Docs (§14) | `docs/` is empty. `README.md`, `.env.example`, and `BROWSER_TEST_REPORT.md` exist, but `DATA_SOURCES.md`, `DATA_IMPORT_REPORT.md`, `AI_AGENT_ARCHITECTURE.md`, `TEST_REPORT.md`, and `DEMO_GUIDE.md` do not. | **Medium** | `docs/` empty; root file list |
| G-19 | Testing (§13) | No dataset/import tests, no migration assertions in pytest, no tool-permission matrix tests, no live-Gemini test (key unavailable), and no dedicated map/clustering tests. Existing 10 tests cover core API workflows, role enforcement (coarse), rejection/reassignment, completion/verification, leave, analytics/audit, chat creation/rejection, and upload validation. | **Medium** | `tests/test_api.py` (10 tests) |
| G-20 | Data libraries (§2) | `openpyxl` and `shapely` are available; `pandas`, `fiona`, `geopandas`, and `shapefile` are not. XLSX/CSV/GeoJSON are feasible; Shapefile is not practical without adding a reader (e.g., pyshp). `openpyxl` is not declared in `requirements.txt`. | **Low/Medium** | Environment check; `requirements.txt` |

---

## 5. Baseline verification details

- **Backend:** 10 passed. Coverage includes health/demo login, role enforcement, citizen registration/complaint assignment, rejection reason + reassignment, employee completion upload + municipal verification, leave recording (not faked), analytics/audit trails, chat citizen complaint creation, chat employee rejection, and upload validation.
- **Frontend:** `npm run build` runs `tsc --noEmit` and Vite build successfully. Chunk-size warning only (Leaflet/charts bundle).
- **Browser E2E:** 22/22 on the current code (run earlier this session): startup, registration/login, employee/municipal login, role dashboards, text complaint, voice/geolocation, DB persistence, duplicate handling, auto-assignment, accept, reject/reassign, progress, photo completion → pending verification, municipal verification, streetlight status, leave draft/confirm (email skipped because SMTP is off), officer map/status update, search/filter/nav/mobile overflow, and console/network errors.
- **Live Gemini:** not executed. `/api/health` returns `gemini_configured: false`; `SMTP_ENABLED` is false. The app is in demo/fallback mode.
- **Database/migrations:** Alembic initial migration exists; the runtime DB is seeded SQLite. New entities/fields required by §2/§4/§10 will need new migrations (the initial migration cannot represent them without schema changes).

---

## 6. Recommended Phase 2 guardrails

1. Research official sources (data.gov.in, Tamil Nadu/Pudukkottai municipal portals) and record publisher, coverage, format, publication date, licence, retrieval date, and a stable source URL. Do not assume a dataset exists from a search result.
2. If no official dataset is downloadable, document the blocker explicitly and keep labelled demonstration assets separate; never replace missing official data with invented records.
3. Implement `backend/app/data/pudukkottai/` (`importer.py`, `validators.py`, `normalizer.py`, `geojson_exporter.py`, `metadata.py`) plus `services/streetlight_service.py`; support CSV, XLSX, GeoJSON, and Shapefile only if a practical reader is added.
4. Add `DatasetImport`/provenance fields and a safe re-import strategy (idempotent by source record ID/official asset ID), duplicate detection, coordinate validation, invalid/missing-field reports, and import summaries.
5. Add an administrative import interface with dataset metadata, imported/rejected counts, coverage, last import, and authenticity status.
6. Extend the map to Pudukkottai coordinates/asset data, clustering, search, status filters, and the spec's grey unverified/inactive colours, while keeping imported asset data separate from unverified operational status.
7. Keep the app runnable after each stage; do not rebuild from scratch.

---

## 7. Phase 1 conclusion

The existing application is a functional, tested demo with a real (if unverified-without-key) Gemini function-calling agent, a coherent domain model, and strong workflow/verification rules. It is **not yet** a Pudukkottai-focused, officially sourced, permission-hardened, premium-design platform. The highest-priority gaps are data provenance/Pudukkottai integration (G-01–G-06), tool-level authorization (G-07), agent persistence/structure (G-08–G-11), and the frontend design/orb/localization/analytics requirements (G-12–G-16). Phase 2 should begin with data research and the importer, as instructed.