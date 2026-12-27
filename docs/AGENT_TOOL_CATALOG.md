# Luminexus AI agent tool catalog

Status: implemented. The catalog is derived from `backend/app/tools/tools.py` (`_TOOL_SPECS`, `ROLE_TOOL_PERMISSIONS`, `TOOL_HANDLERS`) and `allowed_tool_declarations`.

There are 27 tools. A role only receives declarations for tools allowed for that role, and the server re-authorizes every invocation before execution. "Confirmation" means the tool requires the human's explicit approval in a later message; the approval flag is parsed server-side from the user's message, never supplied by the model. "No" does not mean harmless: writes still enforce role, ownership, audit and state rules.

## Permission and confirmation summary

| Tool | Allowed roles | Confirmation |
|---|---|---|
| `identify_streetlight` | citizen, employee, municipal | no |
| `check_duplicate_complaint` | citizen | no |
| `register_complaint` | citizen | no |
| `prioritize_complaint` | municipal | no |
| `find_nearby_available_employee` | municipal | no |
| `assign_maintenance_task` | municipal | no |
| `accept_assignment` | employee | no |
| `reject_assignment` | employee | no |
| `reassign_task` | municipal | no |
| `update_task_progress` | employee | no |
| `upload_completion_evidence` | employee | no |
| `assess_repair_image` | employee, municipal | no |
| `verify_maintenance_record` | municipal | yes |
| `update_streetlight_status` | municipal | no |
| `create_leave_request` | employee | no (chat/draft path sets a pending email approval) |
| `send_leave_email` | employee | yes |
| `propose_verification` | municipal | no (proposal only) |
| `confirm_verification` | municipal | yes |
| `list_leave_requests` | municipal | no |
| `propose_leave_decision` | municipal | no (proposal only) |
| `confirm_leave_decision` | municipal | yes |
| `preview_leave_email` | employee | no (preview/draft path sets a pending email approval) |
| `get_streetlight_records` | citizen, employee, municipal | no |
| `get_employee_records` | employee (own record), municipal | no |
| `get_complaint_analytics` | municipal | no |
| `resolve_task` | citizen, employee, municipal | no |
| `get_complaint_status` | citizen, employee, municipal | no |

## Tool reference

1. `identify_streetlight`
   - Roles: citizen, employee, municipal.
   - Confirmation: no.
   - Purpose: resolve free-text location or GPS coordinates to the nearest registered streetlight. Returns the best match plus up to three candidates with distance, ward, status and location name.
   - Args: `location_text` (required, 3-255 chars), optional `latitude`, `longitude`.
   - Effects: read-only.

2. `check_duplicate_complaint`
   - Roles: citizen.
   - Confirmation: no.
   - Purpose: check whether the same citizen has an open complaint for the same streetlight in the last seven days. Open excludes verified, closed and duplicate statuses.
   - Args: `streetlight_id` (required).
   - Effects: read-only; returns the duplicate complaint and status when one exists.

3. `register_complaint`
   - Roles: citizen.
   - Confirmation: no.
   - Purpose: create a complaint and automatically start the maintenance assignment flow. The caller is expected to check for duplicates first.
   - Args: `location_text` (required, 3-255), `description` (required, 10-2000), `category` (required enum), optional `language` (`en`/`ta`), `latitude`, `longitude`, `streetlight_id`, `photo_url`.
   - Effects: creates the complaint, recomputes priority, creates/assigns a task when an eligible employee exists, notifies the citizen and municipal authority, and writes audit/notification records. Returns the complaint, task and assignment.
   - Notes: duplicate detection is scoped to the requesting citizen. Demo/verified status of the asset is not used to block registration; the agent is instructed to disclose demo/unverified assets.

4. `prioritize_complaint`
   - Roles: municipal.
   - Confirmation: no.
   - Purpose: recompute and persist complaint priority from the reported fault text and category (critical keywords, pole/wiring, flicker/partial light, otherwise low).
   - Args: `complaint_id` (required).
   - Effects: updates the complaint priority and audits the change.

5. `find_nearby_available_employee`
   - Roles: municipal.
   - Confirmation: no.
   - Purpose: score eligible employees for a complaint's task without assigning. Eligibility considers active/available status, required skills, distance, workload and priority. Employees who rejected the task are excluded.
   - Args: `complaint_id` (required), optional `exclude` array of employee IDs.
   - Effects: read-only; returns the ranked candidate and explanation.

6. `assign_maintenance_task`
   - Roles: municipal.
   - Confirmation: no.
   - Purpose: assign the complaint's task to the best eligible employee, or escalate when none exists. Reassignment limit is 3; after that the task and complaint move to pending-unassigned and municipal review is requested.
   - Args: `complaint_id` (required), optional `exclude` array.
   - Effects: creates an assignment, notifies the employee, updates task/complaint status, writes audit records. Returns assignment/candidate/reason.

7. `accept_assignment`
   - Roles: employee.
   - Confirmation: no.
   - Purpose: accept a pending assignment for a task assigned to the authenticated employee.
   - Args: `task_id` (required).
   - Effects: marks the assignment accepted, updates task status, notifies the citizen/municipal authority as appropriate, audits the action. Foreign or unassigned tasks are forbidden.

8. `reject_assignment`
   - Roles: employee.
   - Confirmation: no.
   - Purpose: reject the employee's own active assignment with a reason of at least 10 characters, then trigger reassignment or escalation.
   - Args: `task_id` (required), `reason` (required, 10-1000 chars), optional `category`.
   - Effects: records the rejection and reason, increments rejection counters, attempts reassignment excluding prior rejecters, escalates after the limit, notifies and audits. Returns reassignment result.

9. `reassign_task`
   - Roles: municipal.
   - Confirmation: no.
   - Purpose: reassign a task to another eligible employee, excluding employees who previously rejected it. Escalates after the limit.
   - Args: `task_id` (required).
   - Effects: creates a new assignment, updates status/notifications, audits. Returns reassignment result.

10. `update_task_progress`
    - Roles: employee.
    - Confirmation: no.
    - Purpose: start work or append a progress note on a task assigned to the authenticated employee.
    - Args: `task_id` (required), `action` (`start` or `note`), optional `note` (up to 2000 chars).
    - Effects: transitions the task to in-progress on start, appends progress information, audits. Foreign tasks are forbidden.

11. `upload_completion_evidence`
    - Roles: employee.
    - Confirmation: no.
    - Purpose: attach a previously uploaded completion photograph and move the task to pending municipal verification.
    - Args: `task_id` (required), `file_url` (required; must be an `/uploads/...` path returned by the upload endpoint), optional `notes` (up to 2000).
    - Effects: creates a maintenance evidence record, marks the task completed/pending verification, notifies municipal staff, audits. A photograph is recorded, not treated as proof; municipal verification is still required. Foreign tasks are forbidden.

12. `assess_repair_image`
    - Roles: employee, municipal.
    - Confirmation: no.
    - Purpose: optionally use Gemini vision to assess a completion photograph. The result is advisory only.
    - Args: `image_url` (required, must start with `/uploads/`), optional `task_id`.
    - Effects: when Gemini is configured, calls vision with a bounded prompt and returns a summary; otherwise returns an explicit "unavailable/fallback" result stating that municipal review is required. Employees may only assess tasks assigned to them. No certification is performed by the model.

13. `verify_maintenance_record`
    - Roles: municipal.
    - Confirmation: yes.
    - Purpose: legacy direct verification handler. It requires a pending verification proposal created in an earlier turn plus an explicit approve/reject decision in a later message, and the optional `approve` argument must match the confirmed decision.
    - Args: `task_id` (required), `approve` (required boolean), optional `notes`.
    - Effects: approves or rejects completion evidence, updates the task/streetlight status through the municipal workflow, clears the pending proposal and audits. The primary agent path uses `propose_verification` + `confirm_verification`; this handler remains available for compatibility and is equally gated.

14. `update_streetlight_status`
    - Roles: municipal.
    - Confirmation: no.
    - Purpose: update a streetlight status with optional notes through the municipal workflow (status history is appended).
    - Args: `streetlight_id` (required), `status` (required enum of all streetlight statuses), optional `notes` (up to 1000).
    - Effects: updates the asset, appends status history, audits. Invalid statuses/IDs return errors.

15. `create_leave_request`
    - Roles: employee.
    - Confirmation: no for creation; in chat it sets a pending `leave_email` approval and returns the draft. The direct employee HTTP endpoint creates the pending request and draft without an approval gate on creation.
    - Purpose: create a pending leave request with an email draft. Reason must be at least 10 characters; end must be on/after start; only one pending leave request per employee.
    - Args: `start_date` (required, YYYY-MM-DD or accepted formats), `end_date` (required), `reason` (required, 10-1000).
    - Effects: creates the leave request (pending), creates an email draft record, notifies the employee and a municipal official, audits. Returns the leave, draft and pending approval. Sending is a separate tool.

16. `send_leave_email`
    - Roles: employee.
    - Confirmation: yes (except the explicit employee HTTP send action, which is a direct user action with `direct_action=True`).
    - Purpose: send the employee's leave email after reviewing the draft. It requires a pending `leave_email` approval created earlier (or a direct action), and only the employee's own leave request can be sent.
    - Args: `leave_id` (required).
    - Effects: calls the mail service, records the email outcome on the leave and email record, clears the pending approval, audits. When SMTP is disabled the result is `skipped` and the response explicitly says no delivery occurred. Sending again after sent/skipped/failed is rejected.

17. `propose_verification`
    - Roles: municipal.
    - Confirmation: no (proposal only; it must not mutate).
    - Purpose: prepare a municipal verification proposal for a task in pending-verification or completed status that has evidence. Stores a pending approval with the task ID and returns the proposal.
    - Args: `task_id` (required).
    - Effects: read/proposal only; sets conversation pending approval. Returns approval and a message that no changes were made.

18. `confirm_verification`
    - Roles: municipal.
    - Confirmation: yes (the tool itself is the confirmation execution).
    - Purpose: execute a previously proposed verification after an explicit approve/reject in a later message. Requires the pending proposal ID, the same user/conversation/turn rules, and a valid decision.
    - Args: `proposal_id` (required).
    - Effects: approves or rejects the task through `verify_task`, updates task/streetlight status, clears the pending proposal, notifies and audits. Returns the decision and task. Same-turn confirmation is rejected; a new proposal plus a later confirmation is required.

19. `list_leave_requests`
    - Roles: municipal.
    - Confirmation: no.
    - Purpose: list leave requests by status (default pending), newest/oldest by creation, limited to 100.
    - Args: optional `status` enum of leave statuses.
    - Effects: read-only; returns leave summaries.

20. `propose_leave_decision`
    - Roles: municipal.
    - Confirmation: no (proposal only).
    - Purpose: prepare a municipal leave decision proposal for a pending leave request, storing the leave details in the pending approval.
    - Args: `leave_id` (required).
    - Effects: read/proposal only; sets pending approval. Returns approval and a message that no decision has been made.

21. `confirm_leave_decision`
    - Roles: municipal.
    - Confirmation: yes (the confirmation execution).
    - Purpose: approve or reject a pending leave request using a previously proposed decision, in a later message with an explicit decision.
    - Args: `proposal_id` (required), optional `note` (up to 1000).
    - Effects: updates the leave status/decision metadata, notifies the employee, audits, clears the pending proposal. Returns the decision and leave. Same-turn confirmation is rejected; the leave must still be pending.

22. `preview_leave_email`
    - Roles: employee.
    - Confirmation: no for preview; it sets a pending `leave_email` approval so the next turn can send.
    - Purpose: show the employee's leave email draft and prepare it for explicit confirmation. Does not send.
    - Args: `leave_id` (required; must be the employee's own request).
    - Effects: read/draft plus pending approval. Returns the draft and approval. Requests already sent/skipped/failed cannot be previewed.

23. `get_streetlight_records`
    - Roles: citizen, employee, municipal.
    - Confirmation: no.
    - Purpose: list streetlights with optional search (code/location/ward), status and ward filters, limited to 200.
    - Args: optional `query`, `status`, `ward`.
    - Effects: read-only; returns summaries.

24. `get_employee_records`
    - Roles: employee (own profile only), municipal.
    - Confirmation: no.
    - Purpose: list employee workload/rejection summaries. An employee sees only their own record; municipal users see active employees, optionally filtered by employee code.
    - Args: optional `employee_code` (municipal use).
    - Effects: read-only.

25. `get_complaint_analytics`
    - Roles: municipal.
    - Confirmation: no.
    - Purpose: return dashboard analytics with optional date/status/employee/streetlight/ward filters.
    - Args: optional `start_date`, `end_date`, `status`, `employee_id`, `streetlight_id`, `ward`.
    - Effects: read-only; returns overview and breakdown data from the analytics service.

26. `resolve_task`
    - Roles: citizen, employee, municipal.
    - Confirmation: no.
    - Purpose: resolve a task code (for example `TASK-1001`) to its full task record. Ownership is enforced: municipal all, employee only assigned/own tasks, citizen only tasks for their own complaints.
    - Args: `task_code` (required).
    - Effects: read-only; returns the task or a forbidden/error result.

27. `get_complaint_status`
    - Roles: citizen, employee, municipal.
    - Confirmation: no.
    - Purpose: return a complaint with full history. Ownership is enforced: municipal all, citizen own complaint, employee only complaints attached to tasks assigned to them.
    - Args: `complaint_id` (required).
    - Effects: read-only; returns the complaint and history.

## Cross-tool rules

- Fixed handlers only: the model chooses a named tool and JSON arguments; it cannot run SQL, arbitrary code or arbitrary file paths. Upload-based tools require `/uploads/...` paths.
- Server-side permission matrix: declarations are role-filtered, and `execute_tool` authorizes again before invoking the handler.
- Ownership helpers: employees are limited to their own active assignments/tasks and leave requests; citizens to their own complaints; municipal users have administrative scope.
- Proposals are inert. Confirmation tools require a pending proposal created in an earlier turn by the same user/conversation, plus an explicit server-parsed decision. Same-turn proposals/conclusions are rejected.
- Leave: one pending request per employee; reason length and date order validated; sending is separate from creation; SMTP disabled yields `skipped`, never a sent claim.
- Verification: municipal-only; evidence required; proposal/confirmation required; automatic municipal verification is not performed. A photo alone is not proof.
- Reassignment: at most 3 automatic reassignment attempts; further rejections escalate to municipal review with no further automatic assignment.
- Every tool attempt is recorded in `agent_tool_executions` with redacted arguments, status (running/success/error/forbidden), a bounded result summary and error message. Consequential mutations also write audit-log entries.
- Unknown tools/arguments, wrong types, out-of-range values and enum violations are rejected before execution.
