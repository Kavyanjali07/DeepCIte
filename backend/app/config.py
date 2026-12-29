"""Settings, read from environment variables or backend/.env."""

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    # Any provider with an OpenAI-style /chat/completions endpoint works.
    llm_api_key: str = Field(default="", validation_alias=AliasChoices("LLM_API_KEY", "GROQ_API_KEY"))
    llm_base_url: str = "https://api.groq.com/openai/v1"
    llm_fast_model: str = "openai/gpt-oss-20b"
    llm_strong_model: str = "openai/gpt-oss-120b"
    llm_reasoning_effort: str = "low"  # leave empty if your provider rejects it
    llm_tokens_per_minute: int = 8000  # per model
    llm_requests_per_minute: int = 10  # per model

    tavily_api_key: str = ""

    allowed_origins: str = "http://localhost:3000"
    # Header your host sets with the real visitor IP. Empty means "use the socket address".
    client_ip_header: str = ""

    run_deadline_seconds: float = 120
    max_active_runs: int = 1
    max_waiting_runs: int = 2
    runs_per_ip_per_hour: int = 3
    runs_per_day: int = 15
    heartbeat_seconds: float = 15

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def missing_keys(self) -> list[str]:
        pairs = {"LLM_API_KEY": self.llm_api_key, "TAVILY_API_KEY": self.tavily_api_key}
        return [name for name, value in pairs.items() if not value.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
