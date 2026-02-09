import logging
from typing import Any, Dict, Optional

import httpx

try:
    from ..config import GraphConfig
    from .graph_auth import GraphAuthService
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    from config import GraphConfig
    from services.graph_auth import GraphAuthService

logger = logging.getLogger(__name__)


class GraphUserService:
    def __init__(self, config: GraphConfig, auth_service: GraphAuthService) -> None:
        self._config = config
        self._auth_service = auth_service

    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        token = await self._auth_service.get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        safe_email = email.replace("'", "''")
        params = {"$filter": f"mail eq '{safe_email}'"}
        url = f"{self._config.graph_base_url}/users"

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(url, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise RuntimeError("Failed to reach Microsoft Graph") from exc

        if response.status_code != 200:
            raise RuntimeError(
                f"Graph request failed: {response.status_code} {response.text}"
            )

        payload = response.json()
        values = payload.get("value", [])
        if not values:
            return None
        return values[0]

    async def get_user_by_email_or_upn(self, email: str) -> Optional[Dict[str, Any]]:
        token = await self._auth_service.get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        safe_email = email.replace("'", "''")
        params = {
            "$filter": (
                "mail eq '{email}' or userPrincipalName eq '{email}' "
                "or otherMails/any(m:m eq '{email}')"
            ),
            "$select": "id,mail,userPrincipalName,otherMails",
        }
        params["$filter"] = params["$filter"].format(email=safe_email)
        url = f"{self._config.graph_base_url}/users"

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(url, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise RuntimeError("Failed to reach Microsoft Graph") from exc

        if response.status_code != 200:
            self._log_correlation_ids(response)
            raise RuntimeError(
                f"Graph request failed: {response.status_code} {response.text}"
            )

        payload = response.json()
        values = payload.get("value", [])
        if not values:
            return None
        return values[0]

    async def reset_password(self, user_id: str, temp_password: str) -> None:
        token = await self._auth_service.get_access_token()
        headers = {"Authorization": f"Bearer {token}"}
        url = f"{self._config.graph_base_url}/users/{user_id}"
        body = {
            "passwordProfile": {
                "password": temp_password,
                "forceChangePasswordNextSignIn": True,
            }
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.patch(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise RuntimeError("Failed to reach Microsoft Graph") from exc

        if response.status_code not in (200, 204):
            self._log_correlation_ids(response)
            raise RuntimeError(
                f"Graph password reset failed: {response.status_code} {response.text}"
            )

    @staticmethod
    def _log_correlation_ids(response: httpx.Response) -> None:
        request_id = response.headers.get("request-id")
        client_request_id = response.headers.get("client-request-id")
        if request_id or client_request_id:
            logger.error(
                "Graph correlation ids request-id=%s client-request-id=%s",
                request_id,
                client_request_id,
            )
