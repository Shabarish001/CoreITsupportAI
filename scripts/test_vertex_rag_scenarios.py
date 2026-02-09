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


QUERIES = [
    "VPN error 809 Windows home wifi",
    "AnyConnect stuck connecting mac",
    "VPN MFA keeps prompting repeatedly",
]


def _embed_query(model_name: str, query: str) -> list[float]:
    model = TextEmbeddingModel.from_pretrained(model_name)
    inputs = [TextEmbeddingInput(text=query, task_type="RETRIEVAL_QUERY")]
    embedding = model.get_embeddings(inputs)[0]
    return embedding.values


def _find_neighbors(
    client: MatchServiceClient,
    *,
    index_endpoint: str,
    deployed_index_id: str,
    embedding: list[float],
    top_k: int = 3,
) -> list:
    request = FindNeighborsRequest(
        index_endpoint=index_endpoint,
        deployed_index_id=deployed_index_id,
        queries=[
            FindNeighborsRequest.Query(
                datapoint=IndexDatapoint(feature_vector=embedding),
                neighbor_count=top_k,
            )
        ],
        return_full_datapoint=True,
    )
    response = client.find_neighbors(request=request)
    return response.nearest_neighbors[0].neighbors if response.nearest_neighbors else []


def main() -> int:
    config = load_vertex_config()
    vertex_init(project=config.project, location=config.region)

    client = MatchServiceClient(
        client_options={"api_endpoint": f"{config.public_endpoint_domain}:443"}
    )

    all_passed = True
    for query in QUERIES:
        embedding = _embed_query(config.embed_model, query)
        neighbors = _find_neighbors(
            client,
            index_endpoint=config.index_endpoint,
            deployed_index_id=config.deployed_index_id,
            embedding=embedding,
            top_k=3,
        )

        print(f"Query: {query}")
        print("id\tscore")
        for neighbor in neighbors[:3]:
            datapoint_id = neighbor.datapoint.datapoint_id
            score = float(neighbor.distance)
            print(f"{datapoint_id}\t{score:.6f}")
        print()

        if not neighbors:
            all_passed = False

    print("PASS" if all_passed else "FAIL")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
