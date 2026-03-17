"""GET /poll/{interaction_id} - return Redis interaction status; trigger completion when complete."""
import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_redis, get_mongo
from app.models.schemas import FulfillmentStatus
from app.services import redis_service, completion_handler
from redis.asyncio import Redis
from motor.motor_asyncio import AsyncIOMotorDatabase

router = APIRouter(prefix="/poll", tags=["poll"])


@router.get("/{interaction_id}")
async def poll_interaction(
    interaction_id: UUID,
    redis: Redis = Depends(get_redis),
    db: AsyncIOMotorDatabase = Depends(get_mongo),
):
    """Return full Redis status for the interaction. If fulfillment_status is complete, run completion in background."""
    status = await redis_service.get_interaction_status(redis, interaction_id)
    if status is None:
        raise HTTPException(status_code=404, detail="Interaction not found")
    # Return as JSON (Pydantic model serializes to dict with mode="json" for UUID/datetime)
    out = status.model_dump(mode="json")
    if status.fulfillment_status == FulfillmentStatus.COMPLETE:
        # Fire-and-forget: persist to Mongo, delete Redis key, clear active interaction
        asyncio.create_task(completion_handler.run_completion(redis, db, interaction_id))
    return out
