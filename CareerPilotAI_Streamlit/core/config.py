"""Configuration loader that reads from Streamlit secrets first, then environment / .env."""
import os
from dataclasses import dataclass
from functools import lru_cache


def _get_secret(key: str, default: str = "") -> str:
    # 1. Try Streamlit secrets when running under Streamlit
    try:
        import streamlit as st
        if key in st.secrets:
            val = st.secrets[key]
            return str(val) if val is not None else default
    except Exception:
        pass
    # 2. Fallback to environment variable
    val = os.getenv(key)
    if val is not None:
        return val
    return default


@dataclass
class Settings:
    supabase_url: str = "https://fighgwrxqjvyqakkzvuj.supabase.co"
    supabase_service_role_key: str = ""
    jwt_secret: str = "careerpilot-change-me-in-secrets"
    encryption_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    use_memory_db: bool = False
    max_upload_mb: int = 10
    admin_username: str = "admin"
    admin_email: str = "admin@careerpilot.local"
    admin_password: str = "Admin@12345"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    url = _get_secret("SUPABASE_URL", "https://fighgwrxqjvyqakkzvuj.supabase.co").strip()
    key = _get_secret("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    mem_flag = _get_secret("USE_MEMORY_DB", "").strip().lower()
    use_memory = mem_flag in ("1", "true", "yes") or (not key)
    max_mb_raw = _get_secret("MAX_UPLOAD_MB", "10").strip()
    try:
        max_mb = max(1, int(max_mb_raw))
    except ValueError:
        max_mb = 10
    return Settings(
        supabase_url=url,
        supabase_service_role_key=key,
        jwt_secret=_get_secret("JWT_SECRET", "careerpilot-change-me-in-secrets").strip(),
        encryption_key=_get_secret("ENCRYPTION_KEY", "").strip(),
        gemini_api_key=_get_secret("GEMINI_API_KEY", "").strip(),
        gemini_model=_get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        use_memory_db=use_memory,
        max_upload_mb=max_mb,
        admin_username=_get_secret("ADMIN_USERNAME", "admin").strip(),
        admin_email=_get_secret("ADMIN_EMAIL", "admin@careerpilot.local").strip(),
        admin_password=_get_secret("ADMIN_PASSWORD", "Admin@12345"),
    )
