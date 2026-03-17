"""HTTP client to Agent services. Resolves agent URL from MongoDB agents collection."""
import logging

import httpx

from app.models.schemas import AgentDocument, AgentQuery

logger = logging.getLogger(__name__)


async def call_agent(
    http_client: httpx.AsyncClient,
    agent_doc: AgentDocument,
    query: AgentQuery,
) -> None:
    """
    POST AgentQuery to the agent's endpoint (agent_endpoint from DB).
    Fire-and-forget; Agent writes results to Redis asynchronously.
    """
    url = agent_doc.agent_endpoint.rstrip("/")
    if not url.endswith("/SuperAgent"):
        url = f"{url}/SuperAgent" if "/SuperAgent" not in url else url
    payload = query.model_dump(mode="json")
    try:
        resp = await http_client.post(url, json=payload, timeout=30.0)
        resp.raise_for_status()
    except Exception as e:
        logger.exception("Agent call failed for %s: %s", agent_doc.agent_name, e)
        raise
