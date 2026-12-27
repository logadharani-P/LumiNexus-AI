"""Deterministic tool orchestrator used when Gemini is unavailable.

It is not a hardcoded reply script: every turn still resolves real data through
the same backend tools and persists the same database changes. The chat layer
labels this mode clearly as fallback/demo.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.agents.state import get_state, update_state
from app.tools.tools import ToolContext, execute_tool

TAMIL = re.compile(r"[\u0b80-\u0bff]")
CODE_RE = re.compile(r"\b(?:LUM|TASK)-[A-Z0-9]{3,10}\b", re.IGNORECASE)
DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}-[A-Za-z]{3}-\d{4})\b")
UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)


def _tamil(text: str) -> bool:
    return bool(TAMIL.search(text))


def _code(text: str) -> str | None:
    match = CODE_RE.search(text.upper())
    return match.group(0) if match else None


def _extract_location(text: str) -> str:
    match = re.search(r"\b(?:near|at|around|by|outside|outside of)\s+(.+)$", text, re.IGNORECASE)
    if match:
        return match.group(1).strip().rstrip(" .,:")
    return text.strip().rstrip(" .,:")


def _category(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("flicker", "flicker", "flashing")):
        return "flicker"
    if any(w in low for w in ("dim", "partial", "some light", "half")):
        return "partial_light"
    if any(w in low for w in ("pole", "lean", "leaning", "fallen", "collapsed")):
        return "pole_damage"
    if any(w in low for w in ("wire", "wiring", "exposed", "cable")):
        return "wiring"
    if any(w in low for w in ("not working", "not working at all", "dark", "no light", "dead", "out")):
        return "no_light"
    return "other"


def _parse_dates(text: str) -> tuple[str | None, str | None]:
    matches = DATE_RE.findall(text)
    if not matches:
        return None, None
    formats = ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y")
    parsed: list[str] = []
    for value in matches[:2]:
        for fmt in formats:
            try:
                parsed.append(datetime.strptime(value, fmt).date().isoformat())
                break
            except ValueError:
                continue
    if len(parsed) >= 2:
        return parsed[0], parsed[1]
    if parsed:
        return parsed[0], None
    return None, None


def _task_id(ctx: ToolContext, code: str | None) -> str | None:
    if not code:
        return None
    result = execute_tool("resolve_task", {"task_code": code}, ctx)
    if result.get("ok"):
        return result["task"]["id"]
    return None


def _citizen_reply_registered(result: dict[str, Any], tamil: bool) -> str:
    complaint = result.get("complaint") or {}
    task = result.get("task") or {}
    code = complaint.get("code", "UNKNOWN")
    if result.get("duplicate"):
        return (
            f"An open complaint already exists for this streetlight: {code}. "
            f"Current status: {complaint.get('status')}. No duplicate was created."
        )
    if tamil:
        return (
            f"உங்கள் புகார் வெற்றிகரமாகப் பதிவு செய்யப்பட்டது. உங்கள் புகார் ID: {code}. "
            f"பராமரிப்பு பணியாளரைக் கண்டறிய முயற்சிக்கிறோம்."
        )
    if result.get("assigned") and task:
        employee = task.get("assigned_employee") or "a maintenance employee"
        return (
            f"Your complaint has been successfully registered. Your complaint ID is {code}. "
            f"Task {task.get('code')} has been assigned to {employee}."
        )
    return (
        f"Your complaint has been successfully registered. Your complaint ID is {code}. "
        f"No eligible employee was available; the municipal authority has been notified."
    )


def _citizen_turn(
    ctx: ToolContext, message: str, state: dict[str, Any], location: dict[str, Any] | None
) -> tuple[str, list[dict[str, Any]]]:
    traces: list[dict[str, Any]] = []
    text = message.strip()
    low = text.lower()
    tamil = _tamil(text)
    code = _code(text)

    if code and code.startswith("LUM") and any(w in low for w in ("status", "track", "update", "progress", "where")):
        complaint_id = _complaint_id(ctx, code)
        if complaint_id:
            result = execute_tool("get_complaint_status", {"complaint_id": complaint_id}, ctx)
            traces.append(result)
            complaint = (result.get("complaint") or {})
            return (
                f"Complaint {complaint.get('code', code)} is currently {complaint.get('status')}. "
                f"Task: {complaint.get('task_code') or 'not assigned yet'}. "
                f"Assigned employee: {complaint.get('assigned_employee') or 'pending'}.",
                traces,
            )

    location_text = (location or {}).get("location_text") or _extract_location(text)
    lat = (location or {}).get("latitude")
    lng = (location or {}).get("longitude")

    if state.get("stage") == "awaiting_location":
        location_text = text
        lat = (location or {}).get("latitude") or state.get("latitude")
        lng = (location or {}).get("longitude") or state.get("longitude")

    identify_args: dict[str, Any] = {"location_text": location_text}
    if lat is not None and lng is not None:
        identify_args["latitude"] = float(lat)
        identify_args["longitude"] = float(lng)

    candidates = [location_text]
    words = location_text.split()
    for size in range(len(words) - 1, max(len(words) - 8, 1), -1):
        candidates.append(" ".join(words[:size]))

    identify: dict[str, Any] = {"ok": False}
    for candidate in candidates:
        attempt = dict(identify_args, location_text=candidate)
        identify = execute_tool("identify_streetlight", attempt, ctx)
        traces.append(identify)
        if identify.get("ok"):
            location_text = candidate
            break
    if not identify.get("ok"):
        if code and code.startswith("SL-"):
            streetlight_id = code
            identify = {"ok": True, "streetlight": {"id": streetlight_id, "code": code, "location_name": location_text}}
            traces.append(identify)
        else:
            state.update(
                {
                    "stage": "awaiting_location",
                    "description": text,
                    "location_text": location_text,
                    "latitude": lat,
                    "longitude": lng,
                }
            )
            update_state(state.get("_session_id"), **state)
            return (
                "I could not match that to a registered streetlight. Please share the streetlight ID "
                "(for example SL-101) or a nearby landmark/area, and I will continue the complaint.",
                traces,
            )

    streetlight = identify["streetlight"]
    duplicate = execute_tool("check_duplicate_complaint", {"streetlight_id": streetlight["id"]}, ctx)
    traces.append(duplicate)
    if duplicate.get("duplicate"):
        existing = duplicate.get("complaint") or {}
        return (
            f"An open complaint already exists for this streetlight: {existing.get('code')}. "
            f"Current status: {existing.get('status')}. No duplicate was created.",
            traces,
        )

    register_args: dict[str, Any] = {
        "location_text": streetlight.get("location_name") or location_text,
        "description": text,
        "category": _category(text),
        "language": "ta" if tamil else "en",
        "streetlight_id": streetlight["id"],
    }
    if lat is not None and lng is not None:
        register_args["latitude"] = float(lat)
        register_args["longitude"] = float(lng)
    register = execute_tool("register_complaint", register_args, ctx)
    traces.append(register)
    if not register.get("ok"):
        return f"I could not register the complaint: {register.get('error')}", traces

    # Keep the last complaint for follow-up status questions.
    state["last_complaint_id"] = register["complaint"]["id"]
    state.pop("stage", None)
    return _citizen_reply_registered(register, tamil), traces


def _complaint_id(ctx: ToolContext, code: str) -> str | None:
    # Complaints are resolved through the citizen-facing helper in tools by code.
    from app.models.models import Complaint

    complaint = ctx.db.query(Complaint).filter(Complaint.code == code.upper()).first()
    return complaint.id if complaint else None


def _employee_turn(
    ctx: ToolContext, message: str, state: dict[str, Any]
) -> tuple[str, list[dict[str, Any]]]:
    traces: list[dict[str, Any]] = []
    text = message.strip()
    low = text.lower()
    tamil = _tamil(text)
    code = _code(text)
    task_id = _task_id(ctx, code) if code else None

    if "reject" in low:
        reason = text.split("reject", 1)[1].strip(" :,-")
        if len(reason) < 10:
            return (
                "To reject an assignment you must provide a valid reason (at least 10 characters). "
                "Please tell me why you cannot take the task.",
                traces,
            )
        if not task_id:
            return "Please share the task code (for example TASK-1001) with your rejection reason.", traces
        result = execute_tool(
            "reject_assignment",
            {"task_id": task_id, "reason": reason, "category": "other"},
            ctx,
        )
        traces.append(result)
        if not result.get("ok"):
            return f"Rejection not recorded: {result.get('error')}", traces
        if result.get("reassigned"):
            task = result.get("task") or {}
            return (
                f"Your rejection was recorded and {task.get('code')} has been reassigned to another employee.",
                traces,
            )
        return (
            f"Your rejection was recorded. {task.get('code')} requires municipal review because "
            f"no further employee could be assigned.",
            traces,
        )

    if ("accept" in low or "yes" in low or "ok" in low) and task_id:
        result = execute_tool("accept_assignment", {"task_id": task_id}, ctx)
        traces.append(result)
        if result.get("ok"):
            return f"You accepted {code}. Mark the work as started when you begin.", traces
        return f"Unable to accept: {result.get('error')}", traces

    if any(w in low for w in ("start", "started", "on it", "beginning")) and task_id:
        result = execute_tool("update_task_progress", {"task_id": task_id, "action": "start"}, ctx)
        traces.append(result)
        return ("Work started. Upload your completion photo and summary when finished." if result.get("ok")
                else f"Could not start the task: {result.get('error')}"), traces

    if any(w in low for w in ("complete", "completed", "finished", "done")):
        upload = re.search(r"/uploads/[^\s]+", text)
        if upload and task_id:
            result = execute_tool(
                "upload_completion_evidence",
                {"task_id": task_id, "file_url": upload.group(0), "notes": text[:500]},
                ctx,
            )
            traces.append(result)
            return (
                "Completion evidence submitted and awaiting municipal verification."
                if result.get("ok")
                else f"Evidence could not be attached: {result.get('error')}",
                traces,
            )
        return (
            "Please upload your completion photograph using the task form, then ask me to complete the task. "
            "A photograph alone is not proof; municipal verification is required.",
            traces,
        )

    if "leave" in low:
        start, end = _parse_dates(text)
        if start and end and "confirm" not in low and "send" not in low:
            reason = text.split("leave", 1)[1]
            reason = re.sub(r"\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}-[A-Za-z]{3}-\d{4}", "", reason).strip(" :,-")
            result = execute_tool(
                "create_leave_request",
                {"start_date": start, "end_date": end, "reason": reason or "Leave request"},
                ctx,
            )
            traces.append(result)
            if result.get("ok"):
                leave_id = (result.get("leave") or {}).get("id")
                state["pending_leave_id"] = leave_id
                draft = result.get("email_draft") or {}
                if result.get("requires_confirmation") and draft:
                    return (
                        "Leave request created with an email draft. "
                        f"Draft: to {draft.get('to')}, subject '{draft.get('subject')}'. "
                        "Reply 'confirm send' to email it. Municipal review is required.",
                        traces,
                    )
                return (
                    "Leave request created with an email draft. Review and confirm to send.",
                    traces,
                )
            return f"Leave request not created: {result.get('error')}", traces
        if "confirm" in low or "send" in low:
            pending = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
            leave_id = None
            if pending and pending.get("kind") == "leave_email":
                leave_id = (pending.get("payload") or {}).get("id")
            if not leave_id:
                leave_id = state.get("pending_leave_id")
            if not leave_id:
                return "There is no pending leave request to send.", traces
            result = execute_tool("send_leave_email", {"leave_id": leave_id}, ctx)
            traces.append(result)
            if result.get("ok"):
                state.pop("pending_leave_id", None)
                if result.get("sent"):
                    return "Leave email sent. Municipal review is required.", traces
                return f"{result.get('message')} Municipal review is required.", traces
            return f"Email not sent: {result.get('error')}", traces
        return "Please provide the leave start date, end date and reason (for example: leave from 2027-01-10 to 2027-01-12 for a family appointment).", traces

    if code and any(w in low for w in ("status", "progress", "update")):
        result = execute_tool("resolve_task", {"task_code": code}, ctx)
        traces.append(result)
        task = result.get("task") or {}
        return (
            f"{code} is {task.get('status')}. Assigned employee: {task.get('assigned_employee') or 'unassigned'}.",
            traces,
        )

    # No task code: offer the employee's own record summary.
    result = execute_tool("get_employee_records", {}, ctx)
    traces.append(result)
    employees = result.get("employees") or []
    if employees:
        emp = employees[0]
        return (
            f"You are {emp.get('full_name')} ({emp.get('employee_code')}). "
            f"Active tasks: {emp.get('active_tasks')}. Completed: {emp.get('completed_tasks')}. "
            f"Use a task code to accept, reject, start or complete a job."
        )
    return "Please share a task code so I can help with the assignment.", traces


def _municipal_turn(
    ctx: ToolContext, message: str, state: dict[str, Any]
) -> tuple[str, list[dict[str, Any]]]:
    traces: list[dict[str, Any]] = []
    text = message.strip()
    low = text.lower()
    code = _code(text)

    if any(w in low for w in ("analytics", "dashboard", "report", "statistics")):
        result = execute_tool("get_complaint_analytics", {}, ctx)
        traces.append(result)
        overview = (result.get("analytics") or {}).get("overview", {})
        return (
            f"Streetlights: {overview.get('total_streetlights')} total, "
            f"{overview.get('working')} working, {overview.get('faulty')} faulty, "
            f"{overview.get('maintenance')} in maintenance. "
            f"Pending complaints: {overview.get('pending_complaints')}. "
            f"Verified tasks: {overview.get('verified_tasks')}. "
            f"Employees: {overview.get('total_employees')} total, "
            f"{overview.get('available_employees')} available.",
            traces,
        )

    if "leave" in low and any(word in low for word in ("approve", "reject", "decision")):
        pending = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
        if (
            pending
            and pending.get("kind") == "leave_decision"
            and ctx.user_confirmed
            and ctx.confirmed_decision in ("approve", "reject")
        ):
            result = execute_tool("confirm_leave_decision", {"proposal_id": pending["id"]}, ctx)
            traces.append(result)
            if result.get("ok"):
                return f"Leave request {result.get('decision')}.", traces
            return f"Leave decision failed: {result.get('error')}", traces
        match = UUID_RE.search(text)
        if match:
            result = execute_tool("propose_leave_decision", {"leave_id": match.group(0)}, ctx)
            traces.append(result)
            if result.get("ok"):
                return (
                    "Proposal ready for that leave request. Reply 'confirm approve' or "
                    "'confirm reject' to decide it. No decision has been made yet.",
                    traces,
                )
            return f"Could not prepare the leave decision: {result.get('error')}", traces
        result = execute_tool("list_leave_requests", {"status": "pending"}, ctx)
        traces.append(result)
        leaves = result.get("leaves") or []
        if not leaves:
            return "There are no pending leave requests.", traces
        preview = "; ".join(
            f"{row.get('id')} ({row.get('start_date')} to {row.get('end_date')})" for row in leaves[:8]
        )
        return (
            f"Pending leave requests: {preview}. Reply with the leave ID and 'approve' or 'reject'.",
            traces,
        )

    if "verify" in low or "approval" in low or "verification" in low:
        if code:
            task_id = _task_id(ctx, code)
        else:
            uuid_match = UUID_RE.search(text)
            task_id = uuid_match.group(0) if uuid_match else None
        if not code and not task_id:
            return "Please share the task code you want to verify (for example TASK-1004).", traces
        if not task_id:
            return f"No task found with code {code}.", traces
        pending = ctx.pending_approval if isinstance(ctx.pending_approval, dict) else None
        if (
            pending
            and pending.get("kind") == "verification"
            and (pending.get("payload") or {}).get("task_id") == task_id
            and ctx.user_confirmed
            and ctx.confirmed_decision in ("approve", "reject")
        ):
            result = execute_tool("confirm_verification", {"proposal_id": pending["id"]}, ctx)
            traces.append(result)
            if result.get("ok"):
                return (
                    f"{code} has been {result.get('decision')}. "
                    f"The streetlight status has been updated accordingly.",
                    traces,
                )
            return f"Verification failed: {result.get('error')}", traces
        result = execute_tool("propose_verification", {"task_id": task_id}, ctx)
        traces.append(result)
        if result.get("ok"):
            return (
                f"Proposal ready for {code}. Reply 'confirm approve' or 'confirm reject' to proceed. "
                "No changes have been made yet.",
                traces,
            )
        return f"Could not prepare verification: {result.get('error')}", traces

    if "streetlight" in low or "SL-" in low:
        result = execute_tool("get_streetlight_records", {"query": code or ""}, ctx)
        traces.append(result)
        rows = result.get("streetlights") or []
        if not rows:
            return "No streetlights matched that search."
        preview = "; ".join(
            f"{row['code']} ({row['status']}) at {row['location_name']}" for row in rows[:5]
        )
        return f"{result.get('count', 0)} streetlights matched. {preview}."

    if "employee" in low:
        result = execute_tool("get_employee_records", {}, ctx)
        traces.append(result)
        rows = result.get("employees") or []
        preview = "; ".join(
            f"{row.get('employee_code')} {row.get('full_name')} ({row.get('active_tasks')} active)" for row in rows[:8]
        )
        return f"{result.get('count', 0)} employees loaded. {preview}."

    return (
        "I can help with analytics, complaint verification, streetlight lookups and employee records. "
        "Please specify the task or streetlight code.",
        traces,
    )


def run_fallback_agent(
    role: str,
    message: str,
    ctx: ToolContext,
    session_id: str | None = None,
    location: dict[str, Any] | None = None,
    state: dict[str, Any] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    if state is None:
        state = get_state(session_id)
        if session_id:
            state["_session_id"] = session_id
    if role == "employee":
        reply, traces = _employee_turn(ctx, message, state)
    elif role == "municipal":
        reply, traces = _municipal_turn(ctx, message, state)
    else:
        reply, traces = _citizen_turn(ctx, message, state, location)
    if session_id:
        update_state(session_id, **{k: v for k, v in state.items() if k != "_session_id"})
    return reply, traces