"""Settings from .env plus the YAML config packs in backend/config/."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BACKEND_DIR / "config"

load_dotenv(BACKEND_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    # Supabase Postgres URL, e.g. postgresql+psycopg://postgres.xxx:pwd@aws-0-ap-south-1.pooler.supabase.com:5432/postgres
    # If unset, a local SQLite file is used so the API still runs offline (dev only).
    database_url: str = (os.getenv("DATABASE_URL", "").strip()
                         .replace("postgresql://", "postgresql+psycopg://", 1)
                         .replace("postgres://", "postgresql+psycopg://", 1)
                         ) or f"sqlite:///{(BACKEND_DIR / 'sakshyam_dev.db').as_posix()}"
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    llm_enabled: bool = _bool("LLM_ENABLED", True)
    ingest_enabled: bool = _bool("INGEST_ENABLED", False)  # scheduler off by default; turn on in .env
    ingest_interval_minutes: int = int(os.getenv("INGEST_INTERVAL_MINUTES", "15"))
    ingest_first_run_seconds: int = int(os.getenv("INGEST_FIRST_RUN_SECONDS", "60"))
    cors_origins: list[str] = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    user_agent: str = os.getenv("USER_AGENT", "SakshyamBot/0.1 (research prototype)")

    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_service_role_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    raw_text_keep_days: int = int(os.getenv("RAW_TEXT_KEEP_DAYS", "0"))  # 0 = delete right after export

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    trust_sync_minutes: int = int(os.getenv("TRUST_SYNC_MINUTES", "5"))
    # Passkeys (WebAuthn, e.g. Windows Hello fingerprint). Browsers allow them only on localhost or HTTPS.
    webauthn_rp_id: str = os.getenv("WEBAUTHN_RP_ID", "localhost")
    webauthn_origins: list[str] = [o.strip() for o in os.getenv("WEBAUTHN_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    session_hours: int = int(os.getenv("SESSION_HOURS", "12"))
    # Where the backend's own 7 tables are kept durably: "supabase" (pushed/pulled over REST) or "local".
    backend_store: str = os.getenv("BACKEND_STORE", "local").strip().lower()
    store_push_minutes: int = int(os.getenv("STORE_PUSH_MINUTES", "1"))

    @property
    def trust_mode(self) -> str:
        """Where reports/events/event_sources/alerts come from:
        mirror - read from the teammate's Supabase over REST (service-role key) into a read-only local copy
        direct - DATABASE_URL points at the teammate's Postgres; read the tables in place
        local  - offline: the backend's stand-in runner writes them (dev, tests, mock demo)"""
        explicit = os.getenv("TRUST_MODE", "").strip().lower()
        if explicit in {"mirror", "direct", "local"}:
            return explicit
        if self.is_postgres:
            return "direct"
        if self.supabase_url and self.supabase_service_role_key:
            return "mirror"
        return "local"

    @property
    def trust_owns_tables(self) -> bool:
        """True when the trust pipeline (not this backend) produces reports/events/alerts."""
        return self.trust_mode != "local"


settings = Settings()



def supabase_auth_headers(key: str) -> dict:
    """Headers for Supabase REST. Old-style keys are JWTs and go in both headers; new-style secret keys
    (sb_secret_...) are not JWTs and must only be sent as `apikey`."""
    if key.startswith("sb_"):
        return {"apikey": key}
    return {"apikey": key, "Authorization": f"Bearer {key}"}


@lru_cache
def load_yaml(name: str) -> dict:
    with open(CONFIG_DIR / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def thresholds() -> dict:
    return load_yaml("thresholds")


def categories() -> dict:
    return load_yaml("crime_categories")


def sources_config() -> dict:
    return load_yaml("sources")


def gazetteer() -> dict:
    return load_yaml("gazetteer")


def sensitive_categories() -> set[str]:
    return set(categories().get("sensitive", {}).keys()) | {"pocso", "domestic_violence", "sexual_offence"}
