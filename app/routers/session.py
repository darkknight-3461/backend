"""GET /session/{session_id} - fetch conversation from MongoDB and optional live Redis data for active interaction."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_redis, get_mongo
from app.services import mongo_service, redis_service
from redis.asyncio import Redis
from motor.motor_asyncio import AsyncIOMotorDatabase

router = APIRouter(prefix="/session", tags=["session"])


@router.get("/{session_id}")
async def get_session(
    session_id: UUID,
    redis: Redis = Depends(get_redis),
    db: AsyncIOMotorDatabase = Depends(get_mongo),
):
    """Return conversation document. If current_interaction_id is set, include live Redis data for that interaction."""
    conv = await mongo_service.get_conversation(db, session_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Session not found")
    payload = conv.model_dump(mode="json")
    active_data = None
    if conv.current_interaction_id:
        status = await redis_service.get_interaction_status(redis, conv.current_interaction_id)
        if status:
            active_data = status.model_dump(mode="json")
    payload["active_interaction_data"] = active_data
    return payload
