from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    supabase_url: str = "https://fighgwrxqjvyqakkzvuj.supabase.co"
    supabase_service_role_key: str = ""  # SECRET - server only
    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 60 * 24
    encryption_key: str = ""  # Fernet key for storing the Gemini API key
    cors_origins: str = "http://localhost:5173"
    use_memory_db: bool = False  # tests / local demo without Supabase
    max_upload_mb: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
