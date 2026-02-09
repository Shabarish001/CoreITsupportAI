from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")


def _require_env(key: str) -> str:
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return value


def _optional_env(key: str, default: str) -> str:
    value = os.getenv(key)
    return value if value else default


@dataclass(frozen=True)
class VertexConfig:
    project: str
    region: str
    index_endpoint: str
    deployed_index_id: str
    embed_model: str
    public_endpoint_domain: str


def load_vertex_config() -> VertexConfig:
    region = os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("GOOGLE_CLOUD_LOCATION")
    if not region:
        raise RuntimeError(
            "Missing required environment variable: GOOGLE_CLOUD_REGION "
            "(or GOOGLE_CLOUD_LOCATION)"
        )

    index_endpoint_id = os.getenv("VERTEX_INDEX_ENDPOINT_ID")
    index_endpoint = os.getenv("VERTEX_INDEX_ENDPOINT")
    if index_endpoint:
        full_endpoint = index_endpoint
        if not index_endpoint.startswith("projects/"):
            full_endpoint = (
                f"projects/{_require_env('GOOGLE_CLOUD_PROJECT')}/"
                f"locations/{region}/indexEndpoints/{index_endpoint}"
            )
    elif index_endpoint_id:
        full_endpoint = (
            f"projects/{_require_env('GOOGLE_CLOUD_PROJECT')}/"
            f"locations/{region}/indexEndpoints/{index_endpoint_id}"
        )
    else:
        raise RuntimeError(
            "Missing required environment variable: VERTEX_INDEX_ENDPOINT_ID "
            "(or VERTEX_INDEX_ENDPOINT)"
        )

    return VertexConfig(
        project=_require_env("GOOGLE_CLOUD_PROJECT"),
        region=region,
        index_endpoint=full_endpoint,
        deployed_index_id=_require_env("VERTEX_DEPLOYED_INDEX_ID"),
        embed_model=_optional_env("VERTEX_EMBED_MODEL", "text-embedding-004"),
        public_endpoint_domain=_require_env("VERTEX_PUBLIC_ENDPOINT_DOMAIN"),
    )
