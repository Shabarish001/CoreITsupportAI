import time
from typing import Optional

import httpx

try:
    from ..config import GraphConfig
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    from config import GraphConfig


class GraphAuthService:
    def __init__(self, config: GraphConfig) -> None:
        self._config = config
        self._token: Optional[str] = None
        self._expires_at: float = 0.0

    async def get_access_token(self) -> str:
        now = time.time()
        if self._token and now < self._expires_at - 60:
            return self._token

        data = {
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
            "grant_type": "client_credentials",
            "scope": self._config.scope,
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(self._config.token_url, data=data)
        except httpx.HTTPError as exc:
            raise RuntimeError("Failed to reach Microsoft token endpoint") from exc

        if response.status_code != 200:
            raise RuntimeError(
                f"Token request failed: {response.status_code} {response.text}"
            )

        payload = response.json()
        token = payload.get("access_token")
        expires_in = payload.get("expires_in", 0)
        if not token:
            raise RuntimeError("Token response missing access_token")

        self._token = token
        self._expires_at = now + int(expires_in or 0)
        return token
