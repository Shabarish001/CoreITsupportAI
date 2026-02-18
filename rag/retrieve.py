from __future__ import annotations

from typing import Any, Dict, List, Optional

from google.cloud.aiplatform_v1.services.match_service import MatchServiceClient
from google.cloud.aiplatform_v1.types import FindNeighborsRequest, IndexDatapoint
from vertexai import init as vertex_init
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel

from .config import load_vertex_config


def _metadata_from_datapoint(datapoint: IndexDatapoint) -> Dict[str, Any]:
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


def retrieve_context(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Retrieve relevant KB chunks for a query via Vertex Vector Search.

    TODO: If chunk text is not stored on the datapoint metadata, use the
    datapoint_id to fetch it from the source store.
    """

    config = load_vertex_config()
    vertex_init(project=config.project, location=config.region)

    model = TextEmbeddingModel.from_pretrained(config.embed_model)
    input_item = TextEmbeddingInput(text=query, task_type="RETRIEVAL_QUERY")
    embedding = model.get_embeddings([input_item])[0].values

    client = MatchServiceClient(
        client_options={"api_endpoint": f"{config.public_endpoint_domain}:443"}
    )
    request = FindNeighborsRequest(
        index_endpoint=config.index_endpoint,
        deployed_index_id=config.deployed_index_id,
        queries=[
            FindNeighborsRequest.Query(
                datapoint=IndexDatapoint(feature_vector=embedding),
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
            metadata = _metadata_from_datapoint(datapoint) if datapoint else {}
            text: Optional[str] = None
            if metadata:
                candidate = metadata.get("text")
                if isinstance(candidate, str) and candidate.strip():
                    text = candidate
            contexts.append(
                {
                    "datapoint_id": datapoint.datapoint_id if datapoint else "",
                    "score": float(neighbor.distance),
                    "text": text,
                    "metadata": metadata or None,
                }
            )
    return contexts
