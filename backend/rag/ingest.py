import argparse
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from dotenv import load_dotenv
from google.cloud import aiplatform_v1
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel

try:
    from app.gcp import init_vertex
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    from app.gcp import init_vertex


ALLOWED_CATEGORIES = {"vpn", "software_update"}
DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def chunk_text(text: str, chunk_size: int = DEFAULT_CHUNK_SIZE,
               chunk_overlap: int = DEFAULT_CHUNK_OVERLAP) -> List[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap must be zero or positive.")

    step = chunk_size - chunk_overlap
    if step <= 0:
        raise ValueError("chunk_overlap must be smaller than chunk_size.")

    chunks: List[str] = []
    for start in range(0, len(text), step):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def embed_chunks(chunks: Iterable[str], model_name: str) -> List[List[float]]:
    model = TextEmbeddingModel.from_pretrained(model_name)
    inputs = [TextEmbeddingInput(text=chunk, task_type="RETRIEVAL_DOCUMENT")
              for chunk in chunks]
    embeddings = model.get_embeddings(inputs)
    return [embedding.values for embedding in embeddings]


def _build_restricts(metadata: dict) -> List[aiplatform_v1.IndexDatapoint.Restriction]:
    restricts: List[aiplatform_v1.IndexDatapoint.Restriction] = []
    for key, value in metadata.items():
        if value is None:
            continue
        restricts.append(
            aiplatform_v1.IndexDatapoint.Restriction(
                namespace=key,
                allow_list=[str(value)],
            )
        )
    return restricts


def upsert_datapoints(
    index_resource: str,
    datapoints: List[aiplatform_v1.IndexDatapoint],
    location: str,
) -> int:
    client = aiplatform_v1.IndexServiceClient(
        client_options={"api_endpoint": f"{location}-aiplatform.googleapis.com"}
    )
    request = aiplatform_v1.UpsertDatapointsRequest(
        index=index_resource,
        datapoints=datapoints,
    )
    client.upsert_datapoints(request=request)
    return len(datapoints)


def _read_text_file(path: Path) -> str:
    content = path.read_text(encoding="utf-8")
    if not content.strip():
        raise ValueError(f"Input file is empty: {path}")
    return content


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest documents into Vertex AI Vector Search.")
    parser.add_argument("--category", required=True, choices=sorted(ALLOWED_CATEGORIES))
    parser.add_argument("--source_name", required=True)
    parser.add_argument("--doc_id", required=True)
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--os", dest="os_name")
    parser.add_argument("--chunk_size", type=int, default=DEFAULT_CHUNK_SIZE)
    parser.add_argument("--chunk_overlap", type=int, default=DEFAULT_CHUNK_OVERLAP)
    args = parser.parse_args()

    if args.category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Invalid category: {args.category}")

    repo_root = Path(__file__).resolve().parents[2]
    load_dotenv(repo_root / ".env")

    _require_env("GOOGLE_CLOUD_PROJECT")
    location = _require_env("GOOGLE_CLOUD_LOCATION")
    embed_model = _require_env("VERTEX_EMBED_MODEL")
    index_resource = _require_env("VERTEX_INDEX_RESOURCE")

    init_vertex()

    text = _read_text_file(args.file)
    chunks = chunk_text(text, args.chunk_size, args.chunk_overlap)
    embeddings = embed_chunks(chunks, embed_model)

    created_at = datetime.now(timezone.utc).isoformat()
    datapoints: List[aiplatform_v1.IndexDatapoint] = []
    for idx, vector in enumerate(embeddings):
        metadata = {
            "category": args.category,
            "os": args.os_name,
            "source_name": args.source_name,
            "doc_id": args.doc_id,
            "chunk_idx": idx,
            "created_at": created_at,
        }
        restricts = _build_restricts({
            "category": metadata["category"],
            "os": metadata["os"],
            "source_name": metadata["source_name"],
            "doc_id": metadata["doc_id"],
            "created_at": metadata["created_at"],
        })
        datapoints.append(
            aiplatform_v1.IndexDatapoint(
                datapoint_id=f"{args.category}:{args.doc_id}:{idx}",
                feature_vector=vector,
                restricts=restricts,
                embedding_metadata={
                    "text": chunks[idx],
                },
            )
        )

    upserted = upsert_datapoints(index_resource, datapoints, location)

    print(f"Chunks created: {len(chunks)}")
    print(f"Chunks embedded: {len(embeddings)}")
    print(f"Datapoints upserted: {upserted}")


if __name__ == "__main__":
    main()
