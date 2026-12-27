"""Persistent agent conversations, messages and tool-execution records.

The database is the source of truth for chat history. The fallback agent's
pending-state (for example, awaiting a location or a leave-email confirmation)
is stored in the conversation's JSON state so it survives restarts and is
scoped to its owner.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import AgentConversation, AgentMessage, AgentToolExecution, User


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _title_from(content: str) -> str:
    cleaned = " ".join((content or "").split())
    return (cleaned[:80] + "…") if len(cleaned) > 80 else (cleaned or "New conversation")


def create_conversation(
    db: Session,
    user: User,
    title: str | None = None,
    client_key: str | None = None,
) -> AgentConversation:
    conversation = AgentConversation(
        user_id=user.id,
        role=user.role.value,
        title=title or "New conversation",
        status="active",
        client_key=client_key,
        turn_count=0,
        state={},
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def get_conversation(db: Session, conversation_id: str, user: User) -> AgentConversation | None:
    conversation = db.get(AgentConversation, conversation_id)
    if conversation is None:
        return None
    if conversation.user_id != user.id and not user.is_admin:
        return None
    return conversation


def get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: str | None = None,
    client_key: str | None = None,
) -> AgentConversation:
    if conversation_id:
        conversation = get_conversation(db, conversation_id, user)
        if conversation is None:
            raise PermissionError("Conversation not found or access denied.")
        return conversation
    if client_key:
        existing = (
            db.query(AgentConversation)
            .filter(AgentConversation.user_id == user.id, AgentConversation.client_key == client_key)
            .first()
        )
        if existing:
            return existing
        return create_conversation(db, user, client_key=client_key)
    return create_conversation(db, user)


def list_conversations(db: Session, user: User, limit: int = 50) -> list[dict[str, Any]]:
    statement = db.query(AgentConversation)
    if not user.is_admin:
        statement = statement.filter(AgentConversation.user_id == user.id)
    rows = statement.order_by(AgentConversation.updated_at.desc()).limit(limit).all()
    counts = dict(
        db.query(AgentMessage.conversation_id, func.count(AgentMessage.id))
        .group_by(AgentMessage.conversation_id)
        .all()
    )
    return [
        {
            "id": row.id,
            "title": row.title,
            "role": row.role,
            "status": row.status,
            "turn_count": row.turn_count,
            "message_count": counts.get(row.id, 0),
            "created_at": row.created_at.isoformat(),
            "updated_at": row.updated_at.isoformat(),
        }
        for row in rows
    ]


def add_message(
    db: Session,
    conversation: AgentConversation,
    role: str,
    content: str,
    metadata: dict[str, Any] | None = None,
) -> AgentMessage:
    message = AgentMessage(
        conversation_id=conversation.id,
        role=role,
        content=content,
        metadata_json=metadata,
    )
    db.add(message)
    if role == "user" and conversation.turn_count == 0:
        conversation.title = _title_from(content)
    conversation.updated_at = _now()
    db.commit()
    db.refresh(message)
    db.refresh(conversation)
    return message


def load_history(db: Session, conversation: AgentConversation, limit: int = 20) -> list[dict[str, str]]:
    rows = (
        db.query(AgentMessage)
        .filter(AgentMessage.conversation_id == conversation.id)
        .order_by(AgentMessage.created_at.desc(), AgentMessage.id.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [{"role": row.role, "content": row.content} for row in rows if row.role in ("user", "assistant")]


def get_messages(db: Session, conversation: AgentConversation, limit: int = 500) -> list[dict[str, Any]]:
    rows = (
        db.query(AgentMessage)
        .filter(AgentMessage.conversation_id == conversation.id)
        .order_by(AgentMessage.created_at.asc(), AgentMessage.id.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "role": row.role,
            "content": row.content,
            "metadata": row.metadata_json or {},
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


def _execution_dict(row: AgentToolExecution) -> dict[str, Any]:
    return {
        "id": row.id,
        "tool_name": row.tool_name,
        "execution_status": row.execution_status,
        "input_arguments": row.input_arguments or {},
        "result_summary": row.result_summary,
        "error_message": row.error_message,
        "started_at": row.started_at.isoformat() if row.started_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
    }


def get_executions(
    db: Session,
    conversation: AgentConversation,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    statement = db.query(AgentToolExecution).filter(AgentToolExecution.conversation_id == conversation.id)
    if since is not None:
        statement = statement.filter(AgentToolExecution.started_at >= since)
    rows = statement.order_by(AgentToolExecution.started_at.asc(), AgentToolExecution.id.asc()).all()
    return [_execution_dict(row) for row in rows]


def save_state(db: Session, conversation: AgentConversation, state: dict[str, Any]) -> None:
    conversation.state = state
    conversation.updated_at = _now()
    db.commit()