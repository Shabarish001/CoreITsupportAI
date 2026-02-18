import logging
import os
from pathlib import Path
from typing import Dict, Iterable, Optional

from dotenv import load_dotenv
from google.adk.runners import InMemoryRunner
from google.genai import types
try:
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler
except ImportError:  # pragma: no cover - optional runtime dependency
    App = None
    SocketModeHandler = None

from ..agent import root_agent
from ..audit import (
    audit_context,
    build_validation_blocks,
    clear_audit,
    finalize_audit,
    get_audit,
    get_or_create_audit,
    record_event,
)

logger = logging.getLogger(__name__)

load_dotenv(Path(__file__).resolve().parents[4] / ".env")

_runner = InMemoryRunner(agent=root_agent, app_name="antea_slack_bot")
_last_intent_by_session: Dict[str, str] = {}


def _get_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _extract_response_text(events: Iterable) -> Optional[str]:
    last_text = None
    final_text = None

    for event in events:
        if getattr(event, "error_message", None):
            logger.error("ADK event error: %r", event)
            raise RuntimeError(event.error_message)

        content = getattr(event, "content", None)
        if content and getattr(content, "parts", None):
            parts_text = [
                part.text
                for part in content.parts
                if getattr(part, "text", None)
            ]
            if parts_text:
                last_text = "\n".join(parts_text)

        if getattr(event, "turn_complete", False) and last_text:
            final_text = last_text

    return final_text or last_text


def _classify_delivery_response(text: str) -> Optional[bool]:
    lowered = text.lower()
    positive_markers = [
        "yes",
        "got it",
        "received",
        "i got",
        "i received",
        "it worked",
        "resolved",
        "thanks",
    ]
    negative_markers = [
        "no",
        "did not",
        "didn't",
        "not received",
        "haven't",
        "never got",
        "still not",
        "nope",
    ]

    if any(marker in lowered for marker in negative_markers):
        if "no thanks" in lowered:
            return None
        return False
    if any(marker in lowered for marker in positive_markers):
        return True
    return None


def _infer_intent(text: str) -> Optional[str]:
    lowered = text.lower()
    if "vpn" in lowered:
        return "vpn"
    if any(
        marker in lowered
        for marker in ("password", "reset", "login", "credential", "mfa", "2fa")
    ):
        return "credentials"
    if any(marker in lowered for marker in ("update", "patch", "upgrade", "software")):
        return "software_update"
    return None


def _apply_intent_context(text: str, session_id: str) -> str:
    inferred = _infer_intent(text)
    if inferred:
        _last_intent_by_session[session_id] = inferred
        return f"Intent: {inferred}. User says: {text}"
    last_intent = _last_intent_by_session.get(session_id)
    if not last_intent:
        return text
    return f"Continue prior {last_intent} issue. User says: {text}"


def _is_escalation_response(text: str) -> bool:
    lowered = text.lower()
    return "status: escalated" in lowered or "escalate this to the it desk" in lowered


def _classify_audit_command(text: str) -> Optional[bool]:
    lowered = text.lower()
    if "audit" not in lowered:
        return None
    if any(
        marker in lowered
        for marker in ("positive", "resolved", "yes", "received", "thanks", "got it")
    ):
        return True
    if any(marker in lowered for marker in ("negative", "not resolved", "no")):
        return False
    return None


def _send_validation_prompt(say, *, channel_id: str, thread_ts: Optional[str], trail) -> None:
    if trail.validation_sent:
        return
    trail.validation_sent = True
    say(
        channel=channel_id,
        blocks=build_validation_blocks(),
        thread_ts=thread_ts,
        text="Did this resolve your issue?",
    )


def run_agent_message(
    text: str, user_id: str, channel_id: str, thread_ts: Optional[str] = None
) -> str:
    content = types.Content(parts=[types.Part(text=text)], role="user")
    session_id = f"{channel_id}:{user_id}"
    session_service = _runner.session_service
    audit_trail = get_or_create_audit(session_id, user_id, thread_ts)
    if not session_service.get_session_sync(
        app_name=_runner.app_name, user_id=user_id, session_id=session_id
    ):
        session_service.create_session_sync(
            app_name=_runner.app_name, user_id=user_id, session_id=session_id
        )

    with audit_context(audit_trail):
        record_event(
            user=user_id,
            agent_name=root_agent.name,
            action_name="user_message",
            input_data={"text": text},
            output_data=None,
            result="success",
        )
        try:
            response_text = _extract_response_text(
                _runner.run(user_id=user_id, session_id=session_id, new_message=content)
            )
        except Exception as exc:
            record_event(
                user=user_id,
                agent_name=root_agent.name,
                action_name="run_agent",
                input_data={"text": text},
                output_data=str(exc),
                result="failure",
            )
            raise

        record_event(
            user=user_id,
            agent_name=root_agent.name,
            action_name="run_agent",
            input_data={"text": text},
            output_data=response_text,
            result="success",
        )
        record_event(
            user=user_id,
            agent_name=root_agent.name,
            action_name="agent_reply",
            input_data=None,
            output_data=response_text,
            result="success",
        )

    return response_text or "Sorry, I couldn't generate a response."


def handle_direct_message(event: dict, say) -> None:
    if event.get("channel_type") != "im":
        return
    if event.get("subtype") == "bot_message" or event.get("bot_id"):
        return

    text = (event.get("text") or "").strip()
    if not text:
        return
    if text.lower() in {"health", "/health"}:
        say(text="ok", channel=event.get("channel"))
        return

    user_id = event.get("user")
    channel_id = event.get("channel")
    if not user_id or not channel_id:
        logger.warning("Slack message missing user/channel: %s", event)
        return

    session_id = f"{channel_id}:{user_id}"
    trail = get_audit(session_id)
    delivery_confirmed = _classify_delivery_response(text) if trail else None
    if trail and trail.delivery_attempts >= 1 and delivery_confirmed is True:
        trail.awaiting_delivery_confirmation = False
        record_event(
            user=user_id,
            agent_name=root_agent.name,
            action_name="delivery_confirmed",
            input_data={"text": text},
            output_data="confirmed",
            result="success",
        )
        say(text="Glad to hear that.", channel=channel_id)
        _send_validation_prompt(
            say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
        )
        return
    if (
        trail
        and trail.delivery_attempts >= 2
        and delivery_confirmed is False
    ):
        trail.awaiting_delivery_confirmation = False
        say(
            text="Understood. I wasn't able to confirm delivery after a retry.",
            channel=channel_id,
        )
        _send_validation_prompt(
            say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
        )
        return
    if trail and trail.awaiting_delivery_confirmation:
        if delivery_confirmed is True:
            trail.awaiting_delivery_confirmation = False
            record_event(
                user=user_id,
                agent_name=root_agent.name,
                action_name="delivery_confirmed",
                input_data={"text": text},
                output_data="confirmed",
                result="success",
            )
            say(text="Glad to hear that.", channel=channel_id)
            _send_validation_prompt(
                say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
            )
            return
        if delivery_confirmed is False:
            trail.awaiting_delivery_confirmation = False
            if trail.delivery_attempts < 2:
                say(
                    text="Thanks for confirming. I will try one more time.",
                    channel=channel_id,
                )
                try:
                    response = run_agent_message(
                        "I did not receive the temporary password email. "
                        "Please retry the reset and send it again.",
                        user_id,
                        channel_id,
                        thread_ts=event.get("ts"),
                    )
                except Exception as exc:
                    logger.exception("Slack agent error: %s", exc)
                    response = (
                        "Sorry, I hit an error while processing that request. "
                        "Please try again or contact the IT desk."
                    )
                say(text=response, channel=channel_id)
                return

            say(
                text="Understood. I wasn't able to confirm delivery after a retry.",
                channel=channel_id,
            )
            _send_validation_prompt(
                say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
            )
            return

    audit_cmd = _classify_audit_command(text)
    if audit_cmd is not None or "audit" in text.lower():
        if not trail:
            say(
                text="Sorry, I don't have an audit trail for this session yet.",
                channel=channel_id,
            )
            return
        if audit_cmd is None:
            say(text=trail.render_summary(), channel=channel_id)
            return
        summary = finalize_audit(session_id, positive=audit_cmd)
        if summary:
            say(text=summary, channel=channel_id)
        else:
            say(text=trail.render_summary(), channel=channel_id)
        return

    message_text = _apply_intent_context(text, session_id)
    try:
        response = run_agent_message(
            message_text, user_id, channel_id, thread_ts=event.get("ts")
        )
    except Exception as exc:
        logger.exception("Slack agent error: %s", exc)
        response = (
            "Sorry, I hit an error while processing that request. "
            "Please try again or contact the IT desk."
        )

    say(text=response, channel=channel_id)
    if _is_escalation_response(response):
        try:
            _runner.session_service.delete_session_sync(
                app_name=_runner.app_name, user_id=user_id, session_id=session_id
            )
        except Exception:
            logger.exception("Failed to delete Slack session: %s", session_id)
        _last_intent_by_session.pop(session_id, None)
        clear_audit(session_id)
        return
    if trail and delivery_confirmed is True and trail.delivery_attempts >= 1:
        trail.awaiting_delivery_confirmation = False
        _send_validation_prompt(
            say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
        )
        return
    trail = get_audit(session_id)
    if (
        trail
        and trail.ready_for_validation
        and not trail.awaiting_delivery_confirmation
    ):
        _send_validation_prompt(
            say, channel_id=channel_id, thread_ts=event.get("ts"), trail=trail
        )


def handle_validation_response(
    *, user_id: str, channel_id: str, thread_ts: str, resolved: bool, say
) -> None:
    session_id = f"{channel_id}:{user_id}"
    summary = finalize_audit(session_id, positive=resolved)
    if not summary:
        return
    say(text=summary, channel=channel_id, thread_ts=thread_ts)


def build_app() -> App:
    if App is None:
        raise RuntimeError("slack-bolt is not installed. Install it to run the Slack bot.")
    return App(token=_get_env("SLACK_BOT_TOKEN"))


def main() -> None:
    app = build_app()
    app.event("message")(handle_direct_message)

    if SocketModeHandler is None:
        raise RuntimeError("slack-bolt is not installed. Install it to run the Slack bot.")
    handler = SocketModeHandler(app, _get_env("SLACK_APP_TOKEN"))
    handler.start()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
