from dataclasses import dataclass
import os


def _require_env(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return value


@dataclass(frozen=True)
class GraphConfig:
    tenant_id: str
    client_id: str
    client_secret: str
    token_url: str
    scope: str = "https://graph.microsoft.com/.default"
    graph_base_url: str = "https://graph.microsoft.com/v1.0"

    @classmethod
    def from_env(cls) -> "GraphConfig":
        tenant_id = _require_env("TENANT_ID")
        client_id = _require_env("CLIENT_ID")
        client_secret = _require_env("CLIENT_SECRET")
        token_url = (
            f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        )
        return cls(
            tenant_id=tenant_id,
            client_id=client_id,
            client_secret=client_secret,
            token_url=token_url,
        )
