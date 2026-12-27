"""AI agent entry point: Gemini function calling with a labelled fallback."""

from __future__ import annotations

from app.agents.fallback_agent import run_fallback_agent
from app.agents.gemini_agent import run_gemini_agent
from app.core.config import get_settings
from app.tools.tools import ToolContext


def run_agent(
    role: str,
    message: str,
    ctx: ToolContext,
    history: list[dict[str, str]] | None = None,
    session_id: str | None = None,
    location: dict | None = None,
) -> tuple[str, list[dict], str]:
    settings = get_settings()
    if settings.gemini_api_key:
        try:
            reply, traces = run_gemini_agent(role, message, ctx, history, session_id)
            return reply, traces, "gemini"
        except Exception:
            # Fall through to the deterministic tool orchestrator. The client
            # is told the mode so simulated outputs are never misrepresented.
            pass
    reply, traces = run_fallback_agent(role, message, ctx, session_id, location, state=ctx.conversation_state)
    return reply, traces, "fallback"