from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from redis.asyncio import Redis

from .config import get_settings
from .routers import query, poll, session


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    settings = get_settings()
    redis_client = Redis.from_url(settings.redis_url, decode_responses=True)
    mongo_client = AsyncIOMotorClient(settings.mongo_url)
    db: AsyncIOMotorDatabase = mongo_client[settings.mongo_db]
    app.state.redis = redis_client
    app.state.mongo_db = db
    app.state.mongo_client = mongo_client
    try:
        yield
    finally:
        await redis_client.close()
        mongo_client.close()


settings = get_settings()

app = FastAPI(lifespan=lifespan, title="SuperAgent Polling Backend")

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(origin) for origin in settings.cors_origins],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


app.include_router(query.router)
app.include_router(poll.router)
app.include_router(session.router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


def create_app() -> FastAPI:
    return app

