import asyncio
from datetime import datetime, timezone
import platform
import time

from sqlalchemy import text

from backend.app.ai.providers.ollama import check_ollama_status
from backend.app.ai.service import ai_service
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal

_CACHE_TTL_SECONDS = 10.0
_cached_status: dict | None = None
_cached_at: float = 0.0


def _check_database() -> str:
    session = SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        return "connected"
    except Exception:
        return "error"
    finally:
        session.close()


def _check_voice() -> str:
    try:
        import edge_tts  # noqa: F401

        return "connected"
    except Exception:
        return "unavailable"


def _check_documents() -> str:
    try:
        import docx  # noqa: F401
        import openpyxl  # noqa: F401
        import pypdf  # noqa: F401

        return "connected"
    except Exception:
        return "degraded"


async def get_real_system_status(
    scheduler_active: bool = True,
    ws_connections: int = 0,
    force_refresh: bool = False,
) -> dict:
    """Compute real module health checks with a 10s cache for external probes."""
    global _cached_status, _cached_at
    now_mono = time.monotonic()
    if not force_refresh and _cached_status is not None and (now_mono - _cached_at) < _CACHE_TTL_SECONDS:
        return _cached_status

    db_state, ollama_info = await asyncio.gather(
        asyncio.to_thread(_check_database),
        check_ollama_status(timeout_seconds=1.5),
    )

    ollama_state = "connected" if ollama_info.get("running") else "unavailable"
    if not ai_service.is_configured:
        ai_state = "not_configured"
    elif ai_service.provider_mode == "ollama" and ollama_state != "connected":
        ai_state = "unavailable"
    else:
        ai_state = "connected"

    memory_state = "connected" if db_state == "connected" else "unavailable"
    tasks_state = "connected" if db_state == "connected" else "unavailable"
    approvals_state = "connected" if db_state == "connected" else "unavailable"
    scheduler_state = "connected" if scheduler_active else "disconnected"
    automation_state = "connected" if settings.automation_enabled else "not_configured"
    voice_state = _check_voice()
    documents_state = _check_documents()
    research_state = "connected" if settings.research_timeout_seconds > 0 else "not_configured"

    payload = {
        "name": "JARVIS",
        "phase": 2,
        "backend": "online",
        "ai": ai_state,
        "voice": voice_state,
        "memory": memory_state,
        "automation": automation_state,
        "ollama": ollama_state,
        "database": db_state,
        "scheduler": scheduler_state,
        "tasks": tasks_state,
        "approvals": approvals_state,
        "documents": documents_state,
        "research": research_state,
        "websocket": "connected" if ws_connections >= 0 else "disconnected",
        "websocket_connections": ws_connections,
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "system": {
            "operating_system": platform.system(),
            "python": platform.python_version(),
        },
    }
    _cached_status = payload
    _cached_at = now_mono
    return payload
