"""POST /query - accept UserQuery, optional file; auto-select agent if Auto; call Agent and return 202."""
import asyncio
import logging
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from redis.asyncio import Redis
from motor.motor_asyncio import AsyncIOMotorDatabase
import httpx

from app.dependencies import get_redis, get_mongo
from app.models.schemas import (
    AgentEnum,
    AgentNameEnum,
    AgentQuery,
    ActivityEntry,
)
from app.services import (
    redis_service,
    mongo_service,
    agent_router,
    agent_client,
    conversation,
    file_parser,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/query", tags=["query"])

# Allowed file extensions for upload
ALLOWED_EXTENSIONS = {".pdf", ".pptx", ".ppt", ".docx"}


def _user_activity_entry(interaction_id: UUID, user_query: str, body: dict) -> ActivityEntry:
    return ActivityEntry(
        type="user_activity",
        interaction_id=interaction_id,
        activity_type="userQuery",
        agent_name=None,
        body=body,
        timestamp=datetime.utcnow(),
    )


async def _run_agent_call(
    db: AsyncIOMotorDatabase,
    agent_name: str,
    query: AgentQuery,
) -> None:
    """Background: resolve agent from DB and POST to agent endpoint (uses its own HTTP client)."""
    agent_doc = await mongo_service.get_agent_by_name(db, agent_name)
    if not agent_doc:
        logger.error("Agent not found: %s", agent_name)
        return
    async with httpx.AsyncClient() as http_client:
        await agent_client.call_agent(http_client, agent_doc, query)


@router.post("", status_code=202)
async def post_query(
    redis: Redis = Depends(get_redis),
    db: AsyncIOMotorDatabase = Depends(get_mongo),
    session_id: UUID = Form(...),
    interaction_id: UUID = Form(...),
    user_query: str = Form(...),
    agent: AgentEnum = Form(...),
    user_id: UUID | None = Form(None),
    file: UploadFile | None = File(None),
):
    """
    Accept user query and optional file. If agent is Auto, select agent via LLM.
    Initialize Redis, build chat history, call Agent in background, return 202.
    """
    # Use session_id as user_id if not provided
    uid = user_id or session_id
    conv = await mongo_service.get_or_create_conversation(db, session_id, uid)

    file_context: str | None = None
    if file and file.filename and file_parser.is_allowed_extension(file.filename):
        try:
            content = await file.read()
            file_context = file_parser.parse_file(file.filename, content)
        except Exception as e:
            logger.warning("File parse failed: %s", e)

    # 1) Auto mode: LLM selection (used for routing and for superAgentSelection activity)
    selected_agent_name: str = agent.value
    selection = None
    if agent == AgentEnum.AUTO:
        agents = await mongo_service.get_all_agents(db)
        if not agents:
            raise HTTPException(status_code=503, detail="No agents configured")
        selection = await agent_router.select_agent(agents, user_query)
        selected_agent_name = selection.agent.value

    # 2) Initial user_activity and init Redis
    user_body = {"user_query": user_query, "content": user_query}
    if file_context:
        user_body["file_context"] = file_context
    initial_activities = [
        _user_activity_entry(interaction_id, user_query, user_body),
    ]
    await redis_service.init_interaction(redis, session_id, interaction_id, initial_activities)

    # If Auto, append superAgentSelection to Redis
    if selection is not None:
        super_activity = ActivityEntry(
            type="llm_activity",
            interaction_id=interaction_id,
            activity_type="superAgentSelection",
            agent_name=AgentNameEnum.SUPER_AGENT,
            body={"agent": selection.agent.value, "reasoning": selection.reasoning},
            timestamp=datetime.utcnow(),
        )
        await redis_service.append_activity(redis, interaction_id, super_activity)

    # 3) Build current_chat_history (user/assistant only) and AgentQuery
    current_chat_history = conversation.build_chat_history(
        conv.conversation_history,
        user_query,
        file_context=file_context,
    )
    agent_query = AgentQuery(
        user_role="user",
        session_id=session_id,
        interaction_id=interaction_id,
        current_chat_history=current_chat_history,
    )

    # 4) Fire-and-forget call to Agent (task uses its own HTTP client)
    asyncio.create_task(_run_agent_call(db, selected_agent_name, agent_query))

    # 5) Set active interaction in Mongo
    redis_key = f"ccaas_ai_agent_{interaction_id}_status"
    await mongo_service.set_active_interaction(db, session_id, interaction_id, redis_key)

    return {"interaction_id": str(interaction_id), "session_id": str(session_id)}
