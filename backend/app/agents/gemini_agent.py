"""Gemini function-calling agent for the three roles.

The model receives only the tool declarations allowed for its role, validates
every tool call against the declaration schema, executes fixed backend handlers
and records every attempt. Calls are bounded by rounds/tool-call limits, transient
API errors are retried, and repeated calls stop the loop. Without an API key (or
after retries are exhausted) the chat layer uses the deterministic fallback,
which is labelled clearly in the response.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from google import genai
from google.genai import types

from app.agents.state import get_state, update_state
from app.core.config import get_settings
from app.tools.tools import (
    ToolContext,
    allowed_tool_declarations,
    execute_tool,
    validate_tool_args,
)

SYSTEM_PROMPTS = {
    "citizen": (
        "You are the Luminexus AI citizen complaint agent. You help residents report faulty "
        "streetlights. Identify the asset, check for duplicates and register the complaint only "
        "after confirming the right asset. Never claim a complaint was created unless a "
        "register_complaint tool result shows ok=true and includes a complaint code. If multiple "
        "assets match, ask the user to confirm. Ask for a location when missing. If an asset is "
        "demonstration data (is_demo=true) or not verified (verification_status is not approved), "
        "say so. Use tools, not assumptions. Keep replies concise, empathetic and clear. If the "
        "user writes Tamil, reply in Tamil while keeping IDs unchanged."
    ),
    "employee": (
        "You are the Luminexus AI employee work coordinator. You help maintenance employees "
        "accept or reject assignments, start work, record progress, attach evidence and request "
        "leave. Use only tasks assigned to you. Rejection requires a meaningful reason of at "
        "least 10 characters. For leave, create the request and show the email draft; do not send "
        "it until the user explicitly confirms in a later message. Never claim an email was sent "
        "when SMTP is disabled; report the actual status (for example skipped). Never invent task, "
        "employee or leave data and never make employment decisions. If the user writes Tamil, "
        "reply in Tamil."
    ),
    "municipal": (
        "You are the Luminexus AI municipal assistant. You help officials review complaints, "
        "verify repairs, update streetlight status and review analytics. Do not approve without "
        "evidence. For verification or a leave decision, first call the matching propose tool and "
        "wait for the user's explicit confirmation in a later message; do not execute the action "
        "in the same turn. Never claim an email was sent when SMTP is disabled. Do not make "
        "disciplinary or termination decisions. If a record is demonstration data or not verified, "
        "say so. Use tools. If the user writes Tamil, reply in Tamil."
    ),
}


def _gemini_client():
    settings = get_settings()
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(timeout=settings.gemini_timeout_seconds * 1000),
    )


def _is_transient_error(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int) and status in (429, 500, 502, 503, 504):
        return True
    text = str(exc).lower()
    return any(
        token in text
        for token in ("429", "500", "502", "503", "504", "timeout", "temporarily unavailable", "rate limit")
    )


def _generate_with_retry(client, model: str, contents: list, config: types.GenerateContentConfig):
    settings = get_settings()
    last_error: Exception | None = None
    for attempt in range(settings.gemini_retries + 1):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except Exception as exc:
            last_error = exc
            if attempt >= settings.gemini_retries or not _is_transient_error(exc):
                raise
            time.sleep(0.5 * (2**attempt))
    assert last_error is not None
    raise last_error


def _contents_from_history(history: list[dict[str, str]]) -> list[types.Content]:
    contents: list[types.Content] = []
    for turn in history[-12:]:
        role = "user" if turn.get("role") == "user" else "model"
        text = turn.get("content") or ""
        if text:
            contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
    return contents


def _remember(session_id: str | None, traces: list[dict[str, Any]]) -> None:
    if not session_id:
        return
    state = get_state(session_id)
    for trace in traces:
        result = trace.get("result") or {}
        complaint = result.get("complaint")
        if isinstance(complaint, dict) and complaint.get("id"):
            state["last_complaint_id"] = complaint["id"]
        task = result.get("task")
        if isinstance(task, dict) and task.get("id"):
            state["last_task_id"] = task["id"]
    state["updated"] = time.time()
    update_state(session_id, **state)


def _safe_final() -> str:
    return (
        "I reached the maximum number of steps for this request. Please tell me which part you'd "
        "like to continue, or rephrase the request."
    )


def run_gemini_agent(
    role: str,
    message: str,
    ctx: ToolContext,
    history: list[dict[str, str]] | None = None,
    session_id: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    settings = get_settings()
    client = _gemini_client()
    contents = _contents_from_history(history or [])
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))

    traces: list[dict[str, Any]] = []
    final_text = ""
    tool_calls = 0
    repetitions: dict[tuple[str, str], int] = {}
    max_rounds = settings.gemini_max_rounds
    max_calls = settings.gemini_max_tool_calls

    for _round in range(max_rounds):
        response = _generate_with_retry(
            client,
            settings.gemini_model,
            contents,
            types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPTS.get(role, SYSTEM_PROMPTS["citizen"]),
                tools=[types.Tool(function_declarations=allowed_tool_declarations(role))],
                temperature=0.2,
            ),
        )
        if not response.candidates:
            final_text = (response.text or "").strip() or "I could not process that request. Please try again."
            break
        candidate = response.candidates[0]
        function_calls = []
        text_parts = []
        for part in candidate.content.parts or []:
            if part.function_call:
                function_calls.append(part.function_call)
            if part.text:
                text_parts.append(part.text)

        if not function_calls:
            final_text = " ".join(part.strip() for part in text_parts if part and part.strip()).strip()
            break

        model_parts: list[types.Part] = []
        response_parts: list[types.Part] = []
        stop_batch = False
        for call in function_calls:
            name = call.name or ""
            args = dict(call.args or {})
            if tool_calls >= max_calls:
                result = {"ok": False, "error": "Tool call limit reached. Stopping to avoid an endless loop."}
                stop_batch = True
            else:
                valid, error = validate_tool_args(name, args)
                if not valid:
                    result = {"ok": False, "error": f"Invalid arguments: {error}"}
                else:
                    signature = (name, json.dumps(args, sort_keys=True, default=str))
                    repetitions[signature] = repetitions.get(signature, 0) + 1
                    if repetitions[signature] > 2:
                        result = {
                            "ok": False,
                            "error": "This tool has been called repeatedly with the same arguments. Stopping to avoid a loop.",
                        }
                        stop_batch = True
                    else:
                        result = execute_tool(name, args, ctx)
            tool_calls += 1
            traces.append({"name": name, "args": args, "result": result})
            model_parts.append(types.Part(function_call=types.FunctionCall(name=name, args=args)))
            response_parts.append(
                types.Part(
                    function_response=types.FunctionResponse(
                        name=name,
                        response={"tool": name, "result": result},
                    )
                )
            )

        contents.append(types.Content(role="model", parts=model_parts))
        contents.append(types.Content(role="user", parts=response_parts))
        if stop_batch:
            break
    else:
        final_text = ""

    if not final_text:
        final_text = _safe_final()
    _remember(session_id, traces)
    return final_text, traces


def assess_image_with_gemini(image_url: str, task_id: str | None) -> dict[str, Any]:
    """Use Gemini vision to assess a completion photograph.

    This is advisory only; the municipal verification workflow remains required.
    """

    settings = get_settings()
    path = os.path.join(settings.upload_dir.lstrip("/"), image_url.replace("/uploads/", "", 1))
    if not os.path.exists(path):
        return {"ok": False, "status": "unavailable", "assessment": {"summary": "Image file not found."}}
    client = _gemini_client()
    mime = "image/jpeg"
    if image_url.lower().endswith(".png"):
        mime = "image/png"
    elif image_url.lower().endswith(".webp"):
        mime = "image/webp"
    with open(path, "rb") as handle:
        data = handle.read()
    prompt = (
        "Assess this streetlight repair photograph for a municipal maintenance record. "
        "Return a concise assessment of whether the repair appears complete and safe. "
        "Do not certify the repair; municipal verification is still required."
    )
    response = _generate_with_retry(
        client,
        settings.gemini_model,
        [
            types.Part(text=prompt),
            types.Part(inline_data=types.Blob(data=data, mime_type=mime)),
        ],
        types.GenerateContentConfig(temperature=0.2, max_output_tokens=800),
    )
    text = (response.text or "").strip()
    return {
        "ok": True,
        "status": "pass" if text else "pending",
        "assessment": {"source": "gemini-vision", "summary": text[:1200] or "Image received for municipal review."},
    }