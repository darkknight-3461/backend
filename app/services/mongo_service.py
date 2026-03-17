"""MongoDB helpers: conversations and agents collections."""
from uuid import UUID

from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.schemas import ActivityEntry, AgentDocument, ConversationDocument

CONVERSATIONS_COLLECTION = "conversations"
AGENTS_COLLECTION = "agents"


def _doc_to_conversation(doc: dict) -> ConversationDocument:
    if doc is None:
        raise ValueError("Conversation not found")
    # Remove MongoDB _id; Pydantic will coerce str to UUID/datetime
    data = {k: v for k, v in doc.items() if k != "_id"}
    return ConversationDocument.model_validate(data)


def _conversation_to_doc(conv: ConversationDocument) -> dict:
    return conv.model_dump(mode="json")


def _doc_to_agent(doc: dict) -> AgentDocument:
    return AgentDocument.model_validate(doc)


async def get_or_create_conversation(
    db: AsyncIOMotorDatabase,
    session_id: UUID,
    user_id: UUID,
) -> ConversationDocument:
    """Get existing conversation by session_id or create one with empty history."""
    coll = db[CONVERSATIONS_COLLECTION]
    doc = await coll.find_one({"session_id": str(session_id)})
    if doc:
        return _doc_to_conversation(doc)
    new_conv = ConversationDocument(
        session_id=session_id,
        user_id=user_id,
        current_interaction_id=None,
        redis_key_for_current_interaction_id=None,
        conversation_history=[],
    )
    await coll.insert_one(_conversation_to_doc(new_conv))
    return new_conv


async def get_all_agents(db: AsyncIOMotorDatabase) -> list[AgentDocument]:
    """Return all agents (agent_endpoint, agent_name, agent_description) for routing and Auto mode."""
    coll = db[AGENTS_COLLECTION]
    cursor = coll.find({})
    return [_doc_to_agent(d) async for d in cursor]


async def get_agent_by_name(
    db: AsyncIOMotorDatabase,
    agent_name: str,
) -> AgentDocument | None:
    """Return the agent document for the given agent_name, or None."""
    coll = db[AGENTS_COLLECTION]
    doc = await coll.find_one({"agent_name": agent_name})
    if doc is None:
        return None
    return _doc_to_agent(doc)


async def append_activities(
    db: AsyncIOMotorDatabase,
    session_id: UUID,
    activities: list[ActivityEntry],
) -> None:
    """Append activities to the conversation's conversation_history."""
    if not activities:
        return
    coll = db[CONVERSATIONS_COLLECTION]
    # Append as dicts (JSON-serializable)
    to_append = [a.model_dump(mode="json") for a in activities]
    await coll.update_one(
        {"session_id": str(session_id)},
        {"$push": {"conversation_history": {"$each": to_append}}},
    )


async def set_active_interaction(
    db: AsyncIOMotorDatabase,
    session_id: UUID,
    interaction_id: UUID,
    redis_key: str,
) -> None:
    """Set current_interaction_id and redis_key_for_current_interaction_id on the session."""
    coll = db[CONVERSATIONS_COLLECTION]
    await coll.update_one(
        {"session_id": str(session_id)},
        {
            "$set": {
                "current_interaction_id": str(interaction_id),
                "redis_key_for_current_interaction_id": redis_key,
            }
        },
    )


async def clear_active_interaction(db: AsyncIOMotorDatabase, session_id: UUID) -> None:
    """Set current_interaction_id and redis_key_for_current_interaction_id to null."""
    coll = db[CONVERSATIONS_COLLECTION]
    await coll.update_one(
        {"session_id": str(session_id)},
        {"$set": {"current_interaction_id": None, "redis_key_for_current_interaction_id": None}},
    )


async def get_conversation(
    db: AsyncIOMotorDatabase,
    session_id: UUID,
) -> ConversationDocument | None:
    """Fetch the conversation document by session_id. Returns None if not found."""
    coll = db[CONVERSATIONS_COLLECTION]
    doc = await coll.find_one({"session_id": str(session_id)})
    if doc is None:
        return None
    return _doc_to_conversation(doc)
