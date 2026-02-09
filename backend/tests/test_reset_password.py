import os
from types import SimpleNamespace

from fastapi.testclient import TestClient

os.environ.setdefault("TENANT_ID", "test-tenant")
os.environ.setdefault("CLIENT_ID", "test-client")
os.environ.setdefault("CLIENT_SECRET", "test-secret")
os.environ.setdefault("SMTP_HOST", "smtp.test")
os.environ.setdefault("SMTP_PORT", "587")
os.environ.setdefault("SMTP_USER", "noreply@test")
os.environ.setdefault("SMTP_PASSWORD", "test-pass")


def _get_client():
    from app.main import app

    return TestClient(app)


def test_reset_password_success(monkeypatch):
    captured = {}

    async def get_user_by_email_or_upn(email):
        return {"id": "user-123", "otherMails": ["notify@company.com"]}

    async def reset_password(user_id, temp_password):
        captured["user_id"] = user_id
        captured["temp_password"] = temp_password

    from app.routes import identity as identity_module

    def send_temp_password(to_email, temp_password):
        captured["notify_email"] = to_email
        captured["temp_password_email"] = temp_password

    monkeypatch.setattr(
        identity_module,
        "_user_service",
        SimpleNamespace(
            get_user_by_email_or_upn=get_user_by_email_or_upn,
            reset_password=reset_password,
        ),
    )
    monkeypatch.setattr(identity_module, "_email_service", SimpleNamespace(send_temp_password=send_temp_password))

    client = _get_client()
    response = client.post(
        "/reset-password", json={"email": "user@company.com"}
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "emailSent": True}
    assert captured["user_id"] == "user-123"
    assert len(captured["temp_password"]) >= 16
    assert captured["notify_email"] == "notify@company.com"
    assert captured["temp_password_email"]


def test_reset_password_user_not_found(monkeypatch):
    async def get_user_by_email_or_upn(email):
        return None

    async def reset_password(user_id, temp_password):
        raise AssertionError("reset_password should not be called")

    from app.routes import identity as identity_module

    monkeypatch.setattr(
        identity_module,
        "_user_service",
        SimpleNamespace(
            get_user_by_email_or_upn=get_user_by_email_or_upn,
            reset_password=reset_password,
        ),
    )
    monkeypatch.setattr(identity_module, "_email_service", SimpleNamespace(send_temp_password=reset_password))

    client = _get_client()
    response = client.post(
        "/reset-password", json={"email": "missing@company.com"}
    )

    assert response.status_code == 404
