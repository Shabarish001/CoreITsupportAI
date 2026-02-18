from __future__ import annotations

import logging
from typing import Any, Dict, List

try:
    from rag.retrieve import retrieve_context
except ImportError:
    import sys
    from pathlib import Path as _Path

    sys.path.insert(0, str(_Path(__file__).resolve().parents[4]))
    from rag.retrieve import retrieve_context

logger = logging.getLogger(__name__)


async def rag_retrieve(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Retrieve KB context from the vector index."""
    results = retrieve_context(query=query, top_k=top_k)
    results_with_text: List[Dict[str, Any]] = []
    for item in results:
        text = item.get("text")
        if isinstance(text, str) and text.strip():
            results_with_text.append(item)

    datapoint_ids = [item.get("datapoint_id", "") for item in results_with_text]
    logger.info(
        "RAG retrieve: top_k=%s, with_text=%s/%s, datapoint_ids=%s",
        top_k,
        len(results_with_text),
        len(results),
        datapoint_ids,
    )
    for item in results_with_text:
        text = item.get("text", "")
        snippet = text.replace("\n", " ")[:160]
        logger.info("RAG context snippet (%s): %s", item.get("datapoint_id", ""), snippet)

    if not results_with_text:
        logger.warning("RAG retrieve returned no usable text.")
    return results_with_text
