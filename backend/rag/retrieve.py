import os
from typing import Any, Dict, List, Optional

from google.cloud import aiplatform_v1
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel


ALLOWED_CATEGORIES = {"vpn", "software_update"}


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _metadata_from_datapoint(
    datapoint: aiplatform_v1.IndexDatapoint,
) -> Dict[str, Any]:
    metadata: Dict[str, Any] = {}
    for restriction in datapoint.restricts:
        if not restriction.allow_list:
            continue
        if len(restriction.allow_list) == 1:
            metadata[restriction.namespace] = restriction.allow_list[0]
        else:
            metadata[restriction.namespace] = list(restriction.allow_list)
    for restriction in datapoint.numeric_restricts:
        field = restriction._pb.WhichOneof("Value")  # type: ignore[attr-defined]
        if field == "value_int":
            value: Any = restriction.value_int
        elif field == "value_float":
            value = restriction.value_float
        else:
            value = restriction.value_double
        metadata[restriction.namespace] = value
    if datapoint.embedding_metadata:
        for key, value in datapoint.embedding_metadata.items():
            metadata[key] = value
    return metadata


def retrieve_contexts(
    query: str,
    category: str,
    *,
    top_k: int = 5,
    os_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Invalid category: {category}")

    _require_env("GOOGLE_CLOUD_PROJECT")
    location = _require_env("GOOGLE_CLOUD_LOCATION")
    embed_model = _require_env("VERTEX_EMBED_MODEL")
    index_endpoint = _require_env("VERTEX_INDEX_ENDPOINT")
    deployed_index_id = _require_env("VERTEX_DEPLOYED_INDEX_ID")

    model = TextEmbeddingModel.from_pretrained(embed_model)
    input_item = TextEmbeddingInput(text=query, task_type="RETRIEVAL_QUERY")
    embedding = model.get_embeddings([input_item])[0].values

    restricts = [
        aiplatform_v1.IndexDatapoint.Restriction(
            namespace="category",
            allow_list=[category],
        )
    ]
    if os_name:
        restricts.append(
            aiplatform_v1.IndexDatapoint.Restriction(
                namespace="os",
                allow_list=[os_name],
            )
        )

    client = aiplatform_v1.MatchServiceClient(
        client_options={"api_endpoint": f"{location}-aiplatform.googleapis.com"}
    )
    request = aiplatform_v1.FindNeighborsRequest(
        index_endpoint=index_endpoint,
        deployed_index_id=deployed_index_id,
        queries=[
            aiplatform_v1.FindNeighborsRequest.Query(
                datapoint=aiplatform_v1.IndexDatapoint(
                    feature_vector=embedding,
                    restricts=restricts,
                ),
                neighbor_count=top_k,
            )
        ],
        return_full_datapoint=True,
    )
    response = client.find_neighbors(request=request)

    contexts: List[Dict[str, Any]] = []
    for group in response.nearest_neighbors:
        for neighbor in group.neighbors:
            datapoint = neighbor.datapoint
            metadata = _metadata_from_datapoint(datapoint)
            text = metadata.get("text", "")
            contexts.append(
                {
                    "id": datapoint.datapoint_id,
                    "score": float(neighbor.distance),
                    "text": text,
                    "metadata": metadata,
                }
            )
    return contexts
