from types import SimpleNamespace

from app.antea.integrations import slack_bot


def test_handle_direct_message_calls_agent(monkeypatch):
    captured = {}
    say_calls = []

    def fake_run(text, user_id, channel_id):
        captured["text"] = text
        captured["user_id"] = user_id
        captured["channel_id"] = channel_id
        return "handled"

    def fake_say(**kwargs):
        say_calls.append(kwargs)

    monkeypatch.setattr(slack_bot, "run_agent_message", fake_run)

    event = {
        "type": "message",
        "channel_type": "im",
        "user": "U123",
        "channel": "D456",
        "text": "reset my password",
    }
    slack_bot.handle_direct_message(event, fake_say)

    assert captured["text"] == "reset my password"
    assert captured["user_id"] == "U123"
    assert captured["channel_id"] == "D456"
    assert say_calls[0]["text"] == "handled"
    assert say_calls[0]["channel"] == "D456"
    # Validation prompt only appears after at least one audited action.
    assert len(say_calls) == 1


def test_handle_direct_message_ignores_bot_messages(monkeypatch):
    called = {"run": False, "say": False}

    def fake_run(*_args, **_kwargs):
        called["run"] = True
        return "handled"

    def fake_say(*_args, **_kwargs):
        called["say"] = True

    monkeypatch.setattr(slack_bot, "run_agent_message", fake_run)

    event = {
        "type": "message",
        "channel_type": "im",
        "subtype": "bot_message",
        "user": "U123",
        "channel": "D456",
        "text": "hello",
    }
    slack_bot.handle_direct_message(event, fake_say)

    assert called == {"run": False, "say": False}


def test_run_agent_message_uses_session_id(monkeypatch):
    captured = {}

    session_calls = {"get": 0, "create": 0}

    class FakeSessionService:
        def get_session_sync(self, *, app_name, user_id, session_id):
            session_calls["get"] += 1
            return None

        def create_session_sync(self, *, app_name, user_id, session_id):
            session_calls["create"] += 1
            return SimpleNamespace(id=session_id)

    def fake_run(*, user_id, session_id, new_message):
        captured["user_id"] = user_id
        captured["session_id"] = session_id
        captured["content_role"] = new_message.role
        event = SimpleNamespace(
            content=SimpleNamespace(parts=[SimpleNamespace(text="ok")]),
            turn_complete=True,
            error_message=None,
        )
        yield event

    fake_runner = SimpleNamespace(
        run=fake_run, session_service=FakeSessionService(), app_name="antea_slack_bot"
    )
    monkeypatch.setattr(slack_bot, "_runner", fake_runner)

    response = slack_bot.run_agent_message("hi", "U123", "D456")

    assert response == "ok"
    assert captured["user_id"] == "U123"
    assert captured["session_id"] == "D456:U123"
    assert captured["content_role"] == "user"
    assert session_calls["get"] == 1
    assert session_calls["create"] == 1
