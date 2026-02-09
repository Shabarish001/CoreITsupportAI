import logging
import secrets
import string
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import GraphConfig
from ..services.email_service import EmailService, SmtpConfig
from ..services.graph_auth import GraphAuthService
from ..services.graph_user import GraphUserService

router = APIRouter()
logger = logging.getLogger(__name__)

_graph_config = GraphConfig.from_env()
_auth_service = GraphAuthService(_graph_config)
_user_service = GraphUserService(_graph_config, _auth_service)
_email_service = EmailService(SmtpConfig.from_env())


class IdentityCheckRequest(BaseModel):
    email: str


class IdentityCheckResponse(BaseModel):
    verified: bool
    userId: Optional[str] = None


async def simulate_identity_check(email: str) -> IdentityCheckResponse:
    user = await _user_service.get_user_by_email(email)
    if not user:
        logger.info("Identity check: user not found for email=%s", email)
        return IdentityCheckResponse(verified=False)
    return IdentityCheckResponse(verified=True, userId=user.get("id"))


@router.post("/identity-check", response_model=IdentityCheckResponse)
async def identity_check(payload: IdentityCheckRequest) -> IdentityCheckResponse:
    try:
        return await simulate_identity_check(payload.email)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


class ResetPasswordRequest(BaseModel):
    email: str


class ResetPasswordResponse(BaseModel):
    ok: bool
    emailSent: bool


def _generate_temp_password(length: int = 20) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    return "".join(secrets.choice(alphabet) for _ in range(length))


@router.post("/reset-password", response_model=ResetPasswordResponse)
async def reset_password(payload: ResetPasswordRequest) -> ResetPasswordResponse:
    try:
        user = await _user_service.get_user_by_email_or_upn(payload.email)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        temp_password = _generate_temp_password()
        await _user_service.reset_password(user["id"], temp_password)
        email_sent = False
        notify_email = None
        other_mails = user.get("otherMails") or []
        if other_mails:
            notify_email = other_mails[0]

        if notify_email:
            try:
                _email_service.send_temp_password(notify_email, temp_password)
                email_sent = True
            except Exception as exc:
                logger.error("Email send failed for %s: %s", notify_email, exc)

        return ResetPasswordResponse(ok=True, emailSent=email_sent)
    except HTTPException:
        raise
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
