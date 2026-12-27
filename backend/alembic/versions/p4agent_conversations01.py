"""phase 4: persistent agent conversations, messages and tool executions

Revision ID: p4agent_conversations01
Revises: p3pudukkottai01
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "p4agent_conversations01"
down_revision: str | None = "p3pudukkottai01"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_conversations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("client_key", sa.String(length=255), nullable=True),
        sa.Column("turn_count", sa.Integer(), nullable=False),
        sa.Column("state", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "client_key", name="uq_agent_conversation_client_key"),
    )
    op.create_index("ix_agent_conversations_user_id", "agent_conversations", ["user_id"], unique=False)
    op.create_index(
        "ix_agent_conversations_user_updated",
        "agent_conversations",
        ["user_id", "updated_at"],
        unique=False,
    )

    op.create_table(
        "agent_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["agent_conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_messages_conversation_id", "agent_messages", ["conversation_id"], unique=False)
    op.create_index("ix_agent_messages_created_at", "agent_messages", ["created_at"], unique=False)

    op.create_table(
        "agent_tool_executions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("conversation_id", sa.String(length=36), nullable=False),
        sa.Column("tool_name", sa.String(length=120), nullable=False),
        sa.Column("input_arguments", sa.JSON(), nullable=True),
        sa.Column("execution_status", sa.String(length=20), nullable=False),
        sa.Column("result_summary", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["conversation_id"], ["agent_conversations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_agent_tool_executions_conversation_id",
        "agent_tool_executions",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_tool_executions_conversation_started",
        "agent_tool_executions",
        ["conversation_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("agent_tool_executions")
    op.drop_table("agent_messages")
    op.drop_table("agent_conversations")