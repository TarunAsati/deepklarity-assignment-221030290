from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Recipe Extractor & Meal Planner"
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/recipe_extractor",
        alias="DATABASE_URL",
    )
    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    llm_model: str = Field(default="gemini-1.5-flash", alias="LLM_MODEL")
    use_fake_llm: bool = Field(default=True, alias="USE_FAKE_LLM")
    request_timeout_seconds: int = Field(default=25, alias="REQUEST_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
