"""Chat endpoint: persistent, role-scoped, tool-using AI agents.

Every turn is stored in an AgentConversation/AgentMessage pair. Tool calls are
recorded in AgentToolExecution with redacted arguments and a result summary.
Conversation access is limited to the owner or an administrator.
"""

from __future__ import annotations

import copy
import re
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents import run_agent
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.database.session import get_db
from app.schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationCreate,
    ToolExecutionResponse,
)
from app.services.agent_conversations import (
    add_message,
    create_conversation as create_conversation_record,
    get_conversation,
    get_executions,
    get_messages,
    get_or_create_conversation,
    list_conversations,
    load_history,
)
from app.tools.tools import ToolContext

router = APIRouter(prefix="/ai", tags=["ai-agents"])

CONFIRM_RE = re.compile(r"\b(confirm|confirming|approve|approved|send|send it|yes|ok|go ahead)\b", re.IGNORECASE)
REJECT_RE = re.compile(r"\breject\b", re.IGNORECASE)
APPROVE_RE = re.compile(r"\bapprove\b|\bapproved\b", re.IGNORECASE)


def parse_confirmation(message: str) -> tuple[bool, str | None]:
    """Interpret the human's latest turn for approval-gated tools.

    The model never supplies this flag; it is derived from the user's message
    by the server and attached to the tool context.
    """

    text = message.lower()
    confirmed = bool(CONFIRM_RE.search(text))
    decision = None
    if REJECT_RE.search(text):
        decision = "reject"
    elif APPROVE_RE.search(text):
        decision = "approve"
    return confirmed, decision


def _trace_result(trace: dict) -> dict:
    return trace.get("result") or trace


def _extract_refs(traces: list[dict]) -> tuple[str | None, str | None]:
    complaint_id = None
    task_id = None
    for trace in traces:
        result = _trace_result(trace)
        complaint = result.get("complaint")
        if isinstance(complaint, dict) and complaint.get("id"):
            complaint_id = complaint["id"]
        task = result.get("task")
        if isinstance(task, dict) and task.get("id"):
            task_id = task["id"]
    return complaint_id, task_id


def _execution_response(execution: dict[str, Any]) -> ToolExecutionResponse:
    return ToolExecutionResponse(**execution)


def _conversation_summary(conversation) -> dict[str, Any]:
    return {
        "id": conversation.id,
        "title": conversation.title,
        "role": conversation.role,
        "status": conversation.status,
        "turn_count": conversation.turn_count,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


@router.post("/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, user=Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.agent != user.role.value:
        raise HTTPException(status_code=403, detail="You can only use the agent for your own role.")

    try:
        conversation = get_or_create_conversation(
            db,
            user,
            payload.conversation_id,
            payload.session_id,
        )
    except PermissionError:
        raise HTTPException(status_code=403, detail="Conversation not found or access denied.")

    history = load_history(db, conversation, limit=20)
    add_message(db, conversation, "user", payload.message, {"client": "chat"})
    conversation.turn_count += 1
    current_turn = conversation.turn_count
    state = conversation.state if isinstance(conversation.state, dict) else {}
    pending_approval = state.get("pending_approval")
    user_confirmed, confirmed_decision = parse_confirmation(payload.message)

    ctx = ToolContext(
        db,
        user,
        conversation_id=conversation.id,
        conversation_state=state,
        current_turn=current_turn,
        user_confirmed=user_confirmed,
        confirmed_decision=confirmed_decision,
        pending_approval=pending_approval,
        direct_action=False,
    )
    location = None
    if payload.location:
        location = {
            "location_text": payload.location.location_text,
            "latitude": payload.location.latitude,
            "longitude": payload.location.longitude,
        }

    turn_started = datetime.now(timezone.utc)
    try:
        reply, traces, mode = run_agent(
            payload.agent,
            payload.message,
            ctx,
            history=history,
            location=location,
        )
    except Exception:
        safe = "I couldn't complete that request. Please try again or rephrase it."
        add_message(db, conversation, "assistant", safe, {"mode": "fallback", "error": True})
        conversation.state = copy.deepcopy(state)
        conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        executions = get_executions(db, conversation, since=turn_started)
        return ChatResponse(
            reply=safe,
            mode="fallback",
            tool_calls=[],
            conversation_id=conversation.id,
            tool_executions=[_execution_response(item) for item in executions],
            status="error",
            pending_approval=state.get("pending_approval"),
        )

    add_message(
        db,
        conversation,
        "assistant",
        reply,
        {
            "mode": mode,
            "tool_names": [trace.get("name") for trace in traces],
            "pending_approval": bool(state.get("pending_approval")),
        },
    )
    conversation.state = copy.deepcopy(state)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    executions = get_executions(db, conversation, since=turn_started)
    complaint_id, task_id = _extract_refs(traces)
    return ChatResponse(
        reply=reply,
        mode=mode,
        tool_calls=[{"name": trace.get("name"), "ok": bool(_trace_result(trace).get("ok"))} for trace in traces],
        complaint_id=complaint_id,
        task_id=task_id,
        conversation_id=conversation.id,
        tool_executions=[_execution_response(item) for item in executions],
        status="completed",
        pending_approval=state.get("pending_approval"),
    )


@router.get("/status")
def agent_status(user=Depends(get_current_user)):
    settings = get_settings()
    return {
        "gemini_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
        "mode": "gemini" if settings.gemini_api_key else "fallback",
        "persistence": "database",
        "smtp_enabled": settings.smtp_enabled,
        "verification_mode": settings.verification_mode,
        "tool_limits": {
            "max_rounds": settings.gemini_max_rounds,
            "max_tool_calls": settings.gemini_max_tool_calls,
            "retries": settings.gemini_retries,
            "timeout_seconds": settings.gemini_timeout_seconds,
        },
    }


@router.get("/conversations")
def conversations(user=Depends(get_current_user), db: Session = Depends(get_db)):
    items = list_conversations(db, user)
    return {"items": items, "count": len(items)}


@router.post("/conversations")
def create_conversation(
    payload: ConversationCreate | None = None,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = create_conversation_record(db, user, title=payload.title if payload else None)
    return {
        "id": conversation.id,
        "title": conversation.title,
        "role": conversation.role,
        "status": conversation.status,
        "turn_count": conversation.turn_count,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


@router.get("/conversations/{conversation_id}")
def conversation_detail(
    conversation_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation = get_conversation(db, conversation_id, user)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {
        "conversation": _conversation_summary(conversation),
        "messages": get_messages(db, conversation),
        "tool_executions": get_executions(db, conversation),
    }