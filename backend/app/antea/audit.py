from __future__ import annotations

import contextlib
import functools
import inspect
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from contextvars import ContextVar


@dataclass
class AuditEvent:
    timestamp: str
    user: str
    agent_name: str
    action_name: str
    input: Any
    output: Any
    result: str  # "success" | "failure"


@dataclass
class AuditTrail:
    session_id: str
    user_id: str
    thread_ts: Optional[str] = None
    events: List[AuditEvent] = field(default_factory=list)
    final_result: Optional[str] = None  # "positive" | "negative"
    awaiting_delivery_confirmation: bool = False
    delivery_attempts: int = 0
    validation_sent: bool = False
    ready_for_validation: bool = False

    def add_event(self, event: AuditEvent) -> None:
        self.events.append(event)

    def mark_final_result(self, result: str) -> None:
        self.final_result = result

    def render_summary(self) -> str:
        inferred = _infer_result(self)
        result_label = {
            "positive": "RESOLVED",
            "negative": "UNRESOLVED",
        }.get(inferred or "", "PENDING")

        lines = [f"Audit Result: {result_label}", "", "Timeline:"]
        if not self.events:
            lines.append("- No actions recorded.")
            return "\n".join(lines)

        for event in self.events:
            if event.result != "success":
                continue
            message = _format_timeline_event(event)
            if message:
                lines.append(f"- [{event.timestamp}] {message}")

        lines.extend(
            [
                "",
                "Notes:",
                "- Action logged for compliance",
            ]
        )
        if inferred == "positive":
            lines.append("- No escalation required")
        return "\n".join(lines)


def _format_timeline_event(event: AuditEvent) -> str:
    if event.action_name == "user_message":
        text = _summarize_text(event.input)
        return f'User said: "{text}"' if text else "User sent a message"
    if event.action_name == "agent_reply":
        text = _summarize_text(event.output)
        return f'Agent replied: "{text}"' if text else "Agent replied"
    if event.action_name == "run_agent":
        return "User contacted IT support"
    if event.action_name == "identity_check":
        return "User identity verified via email confirmation"
    if event.action_name == "reset_password":
        return "Temporary password generated and sent to registered email"
    if event.action_name == "delivery_confirmed":
        return "User confirmed successful login"
    if event.action_name.endswith("_ticket_close"):
        return "Ticket closed after user confirmation"
    return f"{event.agent_name}.{event.action_name} completed"


def _summarize_text(payload: Any, limit: int = 140) -> str:
    text = ""
    if isinstance(payload, dict):
        text = str(payload.get("text", ""))
    elif isinstance(payload, str):
        text = payload
    else:
        text = str(payload) if payload is not None else ""
    text = text.replace("\n", " ").strip()
    if len(text) > limit:
        return text[:limit].rstrip() + "…"
    return text


def _infer_result(trail: AuditTrail) -> Optional[str]:
    if trail.final_result:
        return trail.final_result
    for event in trail.events:
        if event.action_name == "delivery_confirmed" and event.result == "success":
            return "positive"
    return None


_audit_trails: Dict[str, AuditTrail] = {}
_current_audit: ContextVar[Optional[AuditTrail]] = ContextVar(
    "current_audit", default=None
)


def get_or_create_audit(
    session_id: str, user_id: str, thread_ts: Optional[str]
) -> AuditTrail:
    trail = _audit_trails.get(session_id)
    if trail is None:
        trail = AuditTrail(session_id=session_id, user_id=user_id, thread_ts=thread_ts)
        _audit_trails[session_id] = trail
    if thread_ts:
        trail.thread_ts = thread_ts
    return trail


def get_audit(session_id: str) -> Optional[AuditTrail]:
    return _audit_trails.get(session_id)


def current_audit() -> Optional[AuditTrail]:
    return _current_audit.get()


@contextlib.contextmanager
def audit_context(trail: AuditTrail) -> Iterable[None]:
    token = _current_audit.set(trail)
    try:
        yield
    finally:
        _current_audit.reset(token)


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_event(
    *,
    user: str,
    agent_name: str,
    action_name: str,
    input_data: Any,
    output_data: Any,
    result: str,
) -> None:
    trail = current_audit()
    if trail is None:
        return
    trail.add_event(
        AuditEvent(
            timestamp=_timestamp(),
            user=user,
            agent_name=agent_name,
            action_name=action_name,
            input=input_data,
            output=output_data,
            result=result,
        )
    )
    if action_name.endswith("_ticket_close"):
        trail.ready_for_validation = True
    if action_name == "reset_password" and isinstance(output_data, dict):
        if output_data.get("ok"):
            trail.delivery_attempts += 1
            # Always wait for user confirmation after a reset attempt.
            trail.awaiting_delivery_confirmation = True
            trail.ready_for_validation = True


def audited_tool(tool_func, *, agent_name: str, action_name: Optional[str] = None):
    action = action_name or getattr(tool_func, "__name__", "tool")

    @functools.wraps(tool_func)
    async def _wrapper(*args, **kwargs):
        trail = current_audit()
        user_id = trail.user_id if trail else "unknown"
        try:
            result = await tool_func(*args, **kwargs)
        except Exception as exc:
            record_event(
                user=user_id,
                agent_name=agent_name,
                action_name=action,
                input_data={"args": args, "kwargs": kwargs},
                output_data=str(exc),
                result="failure",
            )
            raise
        record_event(
            user=user_id,
            agent_name=agent_name,
            action_name=action,
            input_data={"args": args, "kwargs": kwargs},
            output_data=result,
            result="success",
        )
        return result

    try:
        _wrapper.__signature__ = inspect.signature(tool_func)
    except (TypeError, ValueError):
        pass
    return _wrapper


def build_validation_blocks() -> List[Dict[str, Any]]:
    return [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": "Did this resolve your issue?"},
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "✅ Yes"},
                    "value": "positive",
                    "action_id": "audit_validation_yes",
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "❌ No"},
                    "value": "negative",
                    "action_id": "audit_validation_no",
                },
            ],
        },
    ]


def finalize_audit(session_id: str, *, positive: bool) -> Optional[str]:
    trail = get_audit(session_id)
    if trail is None:
        return None
    trail.mark_final_result("positive" if positive else "negative")
    return trail.render_summary()


def clear_audit(session_id: str) -> None:
    _audit_trails.pop(session_id, None)
