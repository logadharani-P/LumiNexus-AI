"""Tiny server-side conversation state for the fallback agent.

The Gemini agent is stateless across turns (the client sends history). The
rule-based fallback needs to remember a missing location between turns.
"""

import time
from typing import Any

_TTL_SECONDS = 60 * 60
_STORE: dict[str, dict[str, Any]] = {}


def _purge() -> None:
    now = time.time()
    for key in [k for k, v in _STORE.items() if now - v.get("updated", 0) > _TTL_SECONDS]:
        _STORE.pop(key, None)


def get_state(session_id: str | None) -> dict[str, Any]:
    if not session_id:
        return {}
    _purge()
    return _STORE.setdefault(session_id, {"updated": time.time()})


def update_state(session_id: str | None, **values: Any) -> dict[str, Any]:
    if not session_id:
        return {}
    state = get_state(session_id)
    state.update(values)
    state["updated"] = time.time()
    _STORE[session_id] = state
    return state


def clear_state(session_id: str | None) -> None:
    if session_id:
        _STORE.pop(session_id, None)