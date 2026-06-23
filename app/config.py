from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    model_name: str = "gpt-4o-mini"
    amap_api_key: str = ""
    mongodb_uri: str = ""
    mongodb_database: str = "lvdaner"
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "travel_chunks"
    embedding_provider: str = "local_hash"
    embedding_api_key: str = ""
    embedding_api_base: str = ""
    embedding_model: str = ""
    embedding_dimension: int = 384
    embedding_local_model_path: str = "BAAI/bge-m3"
    embedding_device: str = "cpu"
    vector_search_enabled: bool = True
    auth_enabled: bool = True
    juhe_api_key: str = ""  # 聚合数据 API Key（机票/火车票/酒店/门票）
    travel_api_provider: str = "mock"  # mock / juhe
    demo_username: str = "admin"
    demo_password: str = "123456"
    demo_display_name: str = "WK"

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT


settings = Settings()
