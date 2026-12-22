# server/config.py
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=Path(__file__).parent / ".env", extra="ignore")

    mongodb_uri: str = "mongodb://localhost:27017/aman_lodge"
    secret_key: str  # required: the app will not start without it
    ollama_host: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b"
    vision_model: str = "llama3.2-vision"
    embedding_model: str = "intfloat/multilingual-e5-small"
    vector_store_path: str = "data/vector_store"


settings = Settings()