from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application configuration, populated from environment / .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+psycopg://support:support@localhost:5432/support_agent"

    # LLM (Google Gemini — has a genuinely free tier via AI Studio)
    google_api_key: str = ""
    model_name: str = "gemini-3.5-flash-lite"
    embedding_model: str = "models/gemini-embedding-001"

    # Observability
    langsmith_api_key: str = ""
    langsmith_tracing: bool = False
    langsmith_project: str = "customer-support-agent"

    # App
    app_env: str = "local"
    log_level: str = "INFO"

    # Mock payment gateway failure injection, for exercising the retry/escalation path.
    payment_gateway_failure_rate: float = 0.0

    # Risk thresholds (INR). Kept here, not hard-coded in the risk engine,
    # so policy-version testing (blueprint section 53) can vary them.
    refund_auto_approve_limit: float = 1000.0
    refund_escalation_limit: float = 5000.0

    # Intent classification confidence below which we ask for clarification
    # instead of routing to a domain workflow (blueprint section 10).
    intent_confidence_threshold: float = 0.70


@lru_cache
def get_settings() -> Settings:
    return Settings()
