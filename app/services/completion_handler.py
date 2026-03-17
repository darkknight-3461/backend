"""Background completion: persist Redis activity_history to MongoDB, delete Redis key, clear active interaction."""
import logging
from uuid import UUID

from redis.asyncio import Redis
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.services import redis_service, mongo_service
from app.models.schemas import FulfillmentStatus

logger = logging.getLogger(__name__)


async def run_completion(
    redis: Redis,
    db: AsyncIOMotorDatabase,
    interaction_id: UUID,
) -> None:
    """
    Idempotent: acquire lock, read Redis status, append activities to Mongo,
    clear active interaction, delete Redis key, release lock.
    """
    acquired = await redis_service.acquire_completion_lock(redis, interaction_id)
    if not acquired:
        return
    try:
        status = await redis_service.get_interaction_status(redis, interaction_id)
        if not status or status.fulfillment_status != FulfillmentStatus.COMPLETE:
            return
        session_id = status.session_id
        activities = status.activity_history
        await mongo_service.append_activities(db, session_id, activities)
        await mongo_service.clear_active_interaction(db, session_id)
        await redis_service.delete_interaction(redis, interaction_id)
    except Exception as e:
        logger.exception("Completion handler failed for %s: %s", interaction_id, e)
        raise
    finally:
        await redis_service.release_completion_lock(redis, interaction_id)
