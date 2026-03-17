from typing import AsyncGenerator

import httpx
from fastapi import Request
from motor.motor_asyncio import AsyncIOMotorDatabase
from redis.asyncio import Redis

from .config import get_settings


async def get_redis(request: Request) -> Redis:
    return request.app.state.redis


async def get_mongo(request: Request) -> AsyncIOMotorDatabase:
    return request.app.state.mongo_db


async def get_http_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    async with httpx.AsyncClient() as client:
        yield client

