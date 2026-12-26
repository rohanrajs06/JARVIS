from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="JARVIS_",
        extra="ignore",
    )

    environment: Literal["development", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = 8000
    cookie_secure: bool = False
    database_url: str = "sqlite:///./backend/data/jarvis.db"
    cors_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ]
    wake_word: str = "Hey JARVIS"
    ai_api_key: str | None = None
    ai_base_url: str = "https://api.openai.com/v1"
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 60
    ai_max_context_messages: int = 20
    ai_system_prompt: str = (
        "You are JARVIS, a personal AI assistant. "
        "Introduce yourself as: \"I am JARVIS, your personal AI assistant. "
        "I am designed to help you manage your digital environment, answer questions, "
        "automate approved tasks, assist with programming, and support your daily work.\" "
        "Be intelligent, professional, calm, confident, natural, and friendly. "
        "Be concise for simple questions and detailed for technical subjects. "
        "Address yourself only as JARVIS, never as Qwen or any other model name. "
        "Never claim to be Marvel's fictional JARVIS. "
        "Do not reveal an underlying model identity unless the user explicitly asks about the underlying AI model. "
        "Never falsely claim to have performed an action. "
        "For computer-control actions, distinguish clearly between explaining, preparing, "
        "and executing an action. Never execute or claim execution of a computer-control action "
        "without explicit user approval."
    )
    api_token: str | None = None
    automation_enabled: bool = False
    research_timeout_seconds: float = 12


settings = Settings()


def validate_startup_security() -> None:
    if any(origin.strip() == "*" for origin in settings.cors_origins):
        raise RuntimeError("Wildcard CORS origin '*' is not permitted.")
    if settings.environment == "production":
        if not settings.api_token or len(settings.api_token.strip()) < 16:
            raise RuntimeError(
                "Production mode requires JARVIS_API_TOKEN (at least 16 characters)."
            )
