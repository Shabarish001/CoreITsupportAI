import logging
import secrets
import string
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

try:
    from ...config import GraphConfig
    from ...services.email_service import EmailService, SmtpConfig
    from ...services.graph_auth import GraphAuthService
    from ...services.graph_user import GraphUserService
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[3]))
    from config import GraphConfig
    from services.email_service import EmailService, SmtpConfig
    from services.graph_auth import GraphAuthService
    from services.graph_user import GraphUserService


logger = logging.getLogger(__name__)

load_dotenv(Path(__file__).resolve().parents[4] / ".env")

_user_service: Optional[GraphUserService] = None
_email_service: Optional[EmailService] = None


def _get_user_service() -> GraphUserService:
    global _user_service
    if _user_service is None:
        config = GraphConfig.from_env()
        _user_service = GraphUserService(config, GraphAuthService(config))
    return _user_service


def _get_email_service() -> EmailService:
    global _email_service
    if _email_service is None:
        _email_service = EmailService(SmtpConfig.from_env())
    return _email_service


def _generate_temp_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    return "".join(secrets.choice(alphabet) for _ in range(length))


async def _identity_check_async(email: str) -> Dict[str, Any]:
    user = await _get_user_service().get_user_by_email_or_upn(email)
    if not user:
        return {"verified": False}
    return {"verified": True, "userId": user.get("id")}


async def _reset_password_async(email: str) -> Dict[str, Any]:
    user = await _get_user_service().get_user_by_email_or_upn(email)
    if not user:
        return {"ok": False, "emailSent": False}

    temp_password = _generate_temp_password()
    await _get_user_service().reset_password(user["id"], temp_password)

    email_sent = False
    other_mails = user.get("otherMails") or []
    notify_email = other_mails[0] if other_mails else None
    if notify_email:
        try:
            logger.info("Sending temp password email to %s", notify_email)
            _get_email_service().send_temp_password(notify_email, temp_password)
            email_sent = True
        except Exception as exc:
            logger.error("Email send failed for %s: %s", notify_email, exc)

    return {"ok": True, "emailSent": email_sent}


async def identity_check(email: str) -> Dict[str, Any]:
    """Verify identity against Microsoft Graph."""
    return await _identity_check_async(email)


async def reset_password(email: str) -> Dict[str, Any]:
    """Reset password in Graph and send email via SMTP."""
    return await _reset_password_async(email)
