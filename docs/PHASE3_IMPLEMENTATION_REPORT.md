# Phase 3 — Pudukkottai import, provenance and asset verification

Status: implemented and verified in demo mode.

## 1. Scope and data reality

Phase 3 adds a municipal admin workflow for importing streetlight registry data, tracing every imported asset back to its source record, and verifying assets before they are treated as official.

There is no downloadable Pudukkottai registry dataset available from the public source checked during Phase 2 (`data.gov.in` resource returned HTTP 404; the tender covers GIS layer creation, not a data release). Phase 3 therefore uses a clearly labelled **demo dataset** (`backend/app/data/pudukkottai/demo_streetlights.csv`, 36 synthetic rows) and never presents synthetic values as official assets. The import UI and API are real and accept the city's actual registry files when they become available.

Demo dataset properties:

- 36 rows, record ids `PKD-0001`…`PKD-0036`, official asset ids `PKD-SL-0001`…`PKD-SL-0036`.
- Wards 1–8, mixed statuses/categories, coordinates inside the Pudukkottai demo area.
- Imported rows are marked `is_demo = true` and carry the source dataset/record ids.

## 2. Data model

New/updated schema (migration `p3pudukkottai01.py`):

- `dataset_sources`: registered registry files/sources, jurisdiction, demo flag, provenance metadata.
- `dataset_imports`: import batches with counts, validation snapshot, confirmation/rollback audit data.
- `streetlight_status_history`: append-only old/new status, actor, source and notes for every status change.
- `asset_verifications`: municipal approve/reject decisions with notes and optional evidence URL.
- `streetlights` extensions: `official_asset_id`, `source_dataset_id`, `source_record_id`, `data_quality_status`, `verification_status`, `last_verified_at`, `is_demo`, `original_attributes`.
- `users.is_admin` for the municipal administrator role.
- Status enum length increased to 40 to fit `maintenance_in_progress` and `repair_pending_verification`.

Indexes: `ix_asset_verifications_streetlight_id`, `ix_streetlight_status_history_streetlight_id`, `ix_streetlights_source_dataset_id`, `ix_streetlights_municipality_ward`. A unique constraint on `(source_dataset_id, source_record_id)` prevents the same registry record being imported twice. The legacy `is_demo` index was removed because the column is no longer indexed separately.

## 3. Import pipeline

`backend/app/data/`:

- `normalizer.py` — column aliases, status/category normalization, coordinate/date parsing.
- `validators.py` — range checks, future-date checks, status validation, duplicate keys within a file and against official asset ids.
- `importer.py` — CSV/JSON/GeoJSON parsing, preview (no writes), confirm (writes), rollback (restore deleted rows or revert changed rows from the stored snapshot). The snapshot is persisted as a fresh JSON structure so created/executed ids survive serialization.
- `geojson_export.py` — FeatureCollection export for mapping/externally consumed data.
- `demo.py` — demo source metadata and content provisioning.

Preview reports valid, duplicate and rejected rows with line numbers and reasons. Confirm is an explicit admin action. Rollback restores the pre-import state or removes the imported batch.

## 4. API

Admin (municipal + `is_admin`):

- `GET/POST /api/admin/sources`
- `POST /api/admin/imports/preview` (multipart: `source_id`, `file`)
- `POST /api/admin/imports/demo/preview`
- `GET /api/admin/imports`
- `GET /api/admin/imports/{id}`
- `POST /api/admin/imports/{id}/confirm`
- `POST /api/admin/imports/{id}/rollback`
- `GET /api/admin/provenance/{streetlight_id}`
- `GET /api/admin/export/geojson`

Municipal:

- `GET /api/municipal/streetlights` with `municipality`, `data_quality_status`, `verification_status` filters and search by official asset id/street name.
- `POST /api/municipal/streetlights/{id}/verify` (approve/reject, creates `AssetVerification` and updates verification/data-quality fields).
- `GET /api/municipal/streetlights/{id}/provenance` (source, original attributes, verification history, status history, import batches).

Auth:

- `GET /api/auth/me` and login responses include `is_admin`.

Status changes through the municipal workflow also append `StreetlightStatusHistory` records (source `api`).

## 5. Frontend

- `pages/municipal/DataImport.tsx` — register a source, run demo/file preview, review counts/errors/samples, confirm or rollback, and browse import history.
- `pages/municipal/Dashboard.tsx` — municipality/data-quality/verification filters, map selection, status updates, provenance card with verify/reject, verification records and status history.
- `components/MapView.tsx` — grid clustering with expandable cluster popups, status-based colours, provenance/demo badges, and detail actions.
- `components/Layout.tsx` — role-aware navigation; Data Import is shown only to admins.
- `types.ts` — provenance, verification, status-history, source and import models.

## 6. Verification

- Backend: `python -m pytest -q` → **15 passed** (10 original + 5 Phase 3 tests covering demo confirm/rollback, admin authorization, validation/duplicates, status history/asset verification, and GeoJSON export).
- Migration on a fresh database: `alembic upgrade head` → `downgrade base` → `upgrade head` → `alembic check` all clean.
- API smoke on the seeded dev database: demo preview 36 valid/0 duplicates, confirm 36 imported, Pudukkottai list returns 36, asset verification approves, status history records `working→faulty` with source `api`, GeoJSON export returns 36 features.
- Browser/E2E: **22/22 passed** on a clean seeded database, including citizen complaint creation/duplicate handling, employee accept/reject/reassign/start/complete-with-evidence, municipal verification, leave request, map selection/status update, search/filters/navigation/responsive layout, and console/ failed-request checks.

Additional correctness fixes completed during verification:

- Duplicate complaint detection is scoped to the requesting citizen (previously a new citizen could be shown another citizen's open complaint and receive its code instead of creating their own).
- Seeded legacy lights now carry `municipality = "Coimbatore"` so the municipal filter and dashboard are coherent.
- The municipal status control is addressable by its stable `status` id (test/UI robustness).

## 7. Limitations and notes

- Demo mode only until a real Pudukkottai registry file is supplied; imported demo rows are labelled and are not official assets.
- No real-world email delivery in this environment: SMTP is off, so leave/notification emails are recorded as `skipped`/`draft` and the UI says so. No email send is claimed.
- Gemini is not configured in this environment; the deterministic fallback agent is used and labelled as such.
- SQLite is used for the demo; production deployment would need a configured database and backup strategy.
- `npm audit` reports dependency advisories (2 moderate, 1 high, 1 critical) that were not patched as part of Phase 3.
- The frontend production build succeeds; the main bundle is large (Leaflet/React) and may be code-split in a future pass.

## 8. Files

- Migration: `backend/alembic/versions/p3pudukkottai01.py`
- Data package: `backend/app/data/` (`importer.py`, `normalizer.py`, `validators.py`, `geojson_export.py`, `demo.py`, `pudukkottai/demo_streetlights.csv`)
- API: `backend/app/api/admin.py`, `backend/app/api/municipal.py`, `backend/app/api/auth.py`
- Services: `backend/app/services/serializers.py`, `backend/app/services/workflow.py`, `backend/app/tools/tools.py`
- Models/schema: `backend/app/models/models.py`, `backend/app/schemas/schemas.py`
- Seed: `backend/app/database/seed.py`
- Tests: `backend/tests/test_phase3.py`
- Frontend: `frontend/src/pages/municipal/DataImport.tsx`, `frontend/src/pages/municipal/Dashboard.tsx`, `frontend/src/components/MapView.tsx`, `frontend/src/components/Layout.tsx`, `frontend/src/types.ts`