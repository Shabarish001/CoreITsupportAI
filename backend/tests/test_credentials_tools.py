from types import SimpleNamespace

from app.antea.prompts import load_prompt
from app.antea.tools import credentials_tools as tools


def test_identity_check_verified(monkeypatch):
    async def get_user_by_email_or_upn(email):
        return {"id": "user-123"}

    fake_user_service = SimpleNamespace(
        get_user_by_email_or_upn=get_user_by_email_or_upn
    )
    monkeypatch.setattr(tools, "_get_user_service", lambda: fake_user_service)

    import asyncio

    result = asyncio.run(tools.identity_check("user@company.com"))
    assert result == {"verified": True, "userId": "user-123"}


def test_reset_password_email_sent(monkeypatch):
    captured = {}

    async def get_user_by_email_or_upn(email):
        return {"id": "user-123", "otherMails": ["notify@company.com"]}

    async def reset_password(user_id, temp_password):
        captured["user_id"] = user_id
        captured["temp_password"] = temp_password

    def send_temp_password(to_email, temp_password):
        captured["notify_email"] = to_email
        captured["temp_password_email"] = temp_password

    fake_user_service = SimpleNamespace(
        get_user_by_email_or_upn=get_user_by_email_or_upn,
        reset_password=reset_password,
    )
    fake_email_service = SimpleNamespace(send_temp_password=send_temp_password)

    monkeypatch.setattr(tools, "_get_user_service", lambda: fake_user_service)
    monkeypatch.setattr(tools, "_get_email_service", lambda: fake_email_service)

    import asyncio

    result = asyncio.run(tools.reset_password("user@company.com"))
    assert result == {"ok": True, "emailSent": True}
    assert captured["user_id"] == "user-123"
    assert captured["notify_email"] == "notify@company.com"
    assert len(captured["temp_password"]) >= 16
    assert captured["temp_password_email"]


def test_reset_password_user_not_found(monkeypatch):
    async def get_user_by_email_or_upn(email):
        return None

    fake_user_service = SimpleNamespace(
        get_user_by_email_or_upn=get_user_by_email_or_upn
    )
    monkeypatch.setattr(tools, "_get_user_service", lambda: fake_user_service)

    import asyncio

    result = asyncio.run(tools.reset_password("missing@company.com"))
    assert result == {"ok": False, "emailSent": False}


def test_credentials_prompt_has_deterministic_flow():
    prompt = load_prompt("credentials.md")
    assert "identity_check" in prompt
    assert "reset_password" in prompt
    assert "confirmation" in prompt.lower()
    assert "Confirm reset? yes/no" in prompt
    assert prompt.find("identity_check") < prompt.find("reset_password")
