import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    llm_api_key: str
    llm_base_url: str
    llm_model: str
    database_path: str
    session_ttl_hours: int
    llm_timeout_seconds: float
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is required")
        return cls(
            telegram_bot_token=token,
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
            database_path=os.getenv("DATABASE_PATH", "conflict_bot.sqlite3"),
            session_ttl_hours=int(os.getenv("SESSION_TTL_HOURS", "168")),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "45")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )
