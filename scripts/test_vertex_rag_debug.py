import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from google.cloud.aiplatform_v1.services.match_service import MatchServiceClient
from google.cloud.aiplatform_v1.types import FindNeighborsRequest, IndexDatapoint
from vertexai import init as vertex_init
from vertexai.language_models import TextEmbeddingInput, TextEmbeddingModel

from rag.config import load_vertex_config


def _embed_query(model_name: str, query: str) -> list[float]:
    model = TextEmbeddingModel.from_pretrained(model_name)
    inputs = [TextEmbeddingInput(text=query, task_type="RETRIEVAL_QUERY")]
    embedding = model.get_embeddings(inputs)[0]
    return embedding.values


def _metadata_from_datapoint(datapoint: IndexDatapoint) -> dict:
    metadata = {}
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
            value = restriction.value_int
        elif field == "value_float":
            value = restriction.value_float
        else:
            value = restriction.value_double
        metadata[restriction.namespace] = value
    if datapoint.embedding_metadata:
        for key, value in datapoint.embedding_metadata.items():
            metadata[key] = value
    return metadata


def main() -> int:
    config = load_vertex_config()
    vertex_init(project=config.project, location=config.region)

    query = "VPN error 809 Windows home wifi"
    embedding = _embed_query(config.embed_model, query)

    client = MatchServiceClient(
        client_options={"api_endpoint": f"{config.public_endpoint_domain}:443"}
    )
    request = FindNeighborsRequest(
        index_endpoint=config.index_endpoint,
        deployed_index_id=config.deployed_index_id,
        queries=[
            FindNeighborsRequest.Query(
                datapoint=IndexDatapoint(feature_vector=embedding),
                neighbor_count=5,
            )
        ],
        return_full_datapoint=True,
    )
    response = client.find_neighbors(request=request)

    neighbors = response.nearest_neighbors[0].neighbors if response.nearest_neighbors else []
    if not neighbors:
        print("No neighbors returned.")
        return 1

    for neighbor in neighbors:
        datapoint = neighbor.datapoint
        metadata = _metadata_from_datapoint(datapoint)
        text = metadata.get("text")
        print(f"ID: {datapoint.datapoint_id}")
        print(f"Score: {float(neighbor.distance):.6f}")
        print(f"Metadata keys: {sorted(metadata.keys())}")
        if isinstance(text, str) and text.strip():
            snippet = text.replace("\n", " ")[:240]
            print(f"Text snippet: {snippet}")
        else:
            print("Text snippet: <none>")
        print("-")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
