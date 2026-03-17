from functools import lru_cache
from typing import List

from pydantic import AnyHttpUrl
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379/0"
    mongo_url: str = "mongodb://localhost:27017"
    mongo_db: str = "ccaas_marketplace"

    llm_chat_url: str = "https://ai-icp-ccaas.channels.euw1.dev.aws.cloud.hsbc/llm/qwen/v1/chat/completions"
    llm_model: str = "/mnt/llm/llm_hosting/gpt-oss-20b/model_files"
    llm_reasoning_effort: str = "medium"
    llm_verify_ssl: bool = False

    cors_origins: List[AnyHttpUrl] = []

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

