"""LLM-based agent selection for Auto mode. Uses requests + structured json_schema output."""
import json
from concurrent.futures import ThreadPoolExecutor

import requests

from app.config import get_settings
from app.models.schemas import AgentDocument, AgentEnum, SuperAgentSelection

# Thread pool for sync requests so we don't block the event loop
_executor = ThreadPoolExecutor(max_workers=4)

SUPER_AGENT_SELECTION_SCHEMA = {
    "name": "super_agent_selection",
    "description": "Selected agent and reasoning",
    "schema": {
        "type": "object",
        "properties": {
            "agent": {"type": "string", "description": "One of the available agent names"},
            "reasoning": {"type": "string", "description": "Reasoning for selecting this agent"},
        },
        "required": ["agent", "reasoning"],
        "additionalProperties": False,
    },
    "strict": True,
}


def _call_llm_sync(agents: list[AgentDocument], user_query: str) -> SuperAgentSelection:
    settings = get_settings()
    system_content = (
        "You are a router. Given the user query, choose the single best agent from the list below. "
        "Respond with the agent name exactly as listed and a short reasoning.\n\n"
        "Available agents:\n"
        + "\n".join(f"- {a.agent_name}: {a.agent_description}" for a in agents)
    )
    payload = {
        "messages": [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_query},
        ],
        "model": settings.llm_model,
        "reasoning_effort": settings.llm_reasoning_effort,
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": SUPER_AGENT_SELECTION_SCHEMA,
        },
    }
    resp = requests.post(
        settings.llm_chat_url,
        json=payload,
        headers={"Content-Type": "application/json"},
        verify=settings.llm_verify_ssl,
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    # Handle both direct content and choices[0].message.content
    content = data.get("choices", [{}])[0].get("message", {}).get("content")
    if not content:
        content = data.get("content", "{}")
    if isinstance(content, str):
        parsed = json.loads(content)
    else:
        parsed = content
    agent_name = (parsed.get("agent") or "").strip()
    reasoning = (parsed.get("reasoning") or "").strip()
    # Map string to AgentEnum if it matches
    try:
        agent_enum = AgentEnum(agent_name)
    except ValueError:
        agent_enum = AgentEnum.SME  # fallback
    return SuperAgentSelection(agent=agent_enum, reasoning=reasoning)


async def select_agent(agents: list[AgentDocument], user_query: str) -> SuperAgentSelection:
    """Run LLM agent selection in a thread pool. Returns SuperAgentSelection."""
    import asyncio
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        _executor,
        _call_llm_sync,
        agents,
        user_query,
    )
