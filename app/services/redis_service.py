"""Redis helpers for interaction status key: ccaas_ai_agent_{interaction_id}_status."""
import json
from uuid import UUID

from redis.asyncio import Redis

from app.models.schemas import (
    ActivityEntry,
    FulfillmentStatus,
    RedisInteractionStatus,
)


def _key(interaction_id: UUID) -> str:
    return f"ccaas_ai_agent_{interaction_id}_status"


def _lock_key(interaction_id: UUID) -> str:
    return f"ccaas_ai_agent_{interaction_id}_completing"


async def init_interaction(
    redis: Redis,
    session_id: UUID,
    interaction_id: UUID,
    initial_activities: list[ActivityEntry],
) -> None:
    """Create the Redis key with initial state (fulfillment_status in_progress)."""
    payload = RedisInteractionStatus(
        session_id=session_id,
        interaction_id=interaction_id,
        fulfillment_status=FulfillmentStatus.IN_PROGRESS,
        activity_history=initial_activities,
    )
    key = _key(interaction_id)
    value = payload.model_dump_json()
    await redis.set(key, value)


async def append_activity(redis: Redis, interaction_id: UUID, activity: ActivityEntry) -> None:
    """Read key, append activity to activity_history, write back. Uses WATCH for safety."""
    key = _key(interaction_id)
    while True:
        await redis.watch(key)
        raw = await redis.get(key)
        if raw is None:
            await redis.unwatch()
            raise KeyError(f"Interaction key not found: {key}")
        data = json.loads(raw)
        status = RedisInteractionStatus.model_validate(data)
        status.activity_history.append(activity)
        pipe = redis.pipeline()
        pipe.multi()
        pipe.set(key, status.model_dump_json())
        try:
            await pipe.execute()
            break
        except Exception:
            await redis.unwatch()
            raise


async def get_interaction_status(
    redis: Redis, interaction_id: UUID
) -> RedisInteractionStatus | None:
    """Read and parse the interaction status. Returns None if key does not exist."""
    key = _key(interaction_id)
    raw = await redis.get(key)
    if raw is None:
        return None
    data = json.loads(raw)
    return RedisInteractionStatus.model_validate(data)


async def delete_interaction(redis: Redis, interaction_id: UUID) -> None:
    """Delete the interaction status key."""
    key = _key(interaction_id)
    await redis.delete(key)


async def acquire_completion_lock(redis: Redis, interaction_id: UUID) -> bool:
    """SETNX-based idempotency lock. Returns True if lock acquired, False otherwise."""
    key = _lock_key(interaction_id)
    return await redis.set(key, "1", nx=True)


async def release_completion_lock(redis: Redis, interaction_id: UUID) -> None:
    """Release the completion lock."""
    key = _lock_key(interaction_id)
    await redis.delete(key)
