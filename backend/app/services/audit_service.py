import re

from backend.app.core.database import SessionLocal
from backend.app.models.audit import AuditLog

_LOG_SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{16,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{16,}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._-]{8,}"),
    re.compile(r"(?i)\b(token|api[_-]?key|password|secret)\s*[:=]\s*\S+"),
]


def _scrub_secrets(text: str) -> str:
    cleaned = text
    for pattern in _LOG_SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


def log_activity(
    category: str,
    action: str,
    detail: str = "",
    status: str = "success",
) -> dict:
    """Persist an audit/activity log entry without storing secrets."""
    session = SessionLocal()
    try:
        entry = AuditLog(
            category=category[:50],
            action=action[:120],
            detail=_scrub_secrets(detail)[:2000],
            status=status[:30],
        )
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return {
            "id": entry.id,
            "category": entry.category,
            "action": entry.action,
            "detail": entry.detail,
            "status": entry.status,
            "created_at": entry.created_at.isoformat(),
        }
    except Exception:
        session.rollback()
        return {}
    finally:
        session.close()


def list_activity(limit: int = 40) -> list[dict]:
    session = SessionLocal()
    try:
        entries = (
            session.query(AuditLog)
            .order_by(AuditLog.created_at.desc())
            .limit(max(1, min(limit, 200)))
            .all()
        )
        return [
            {
                "id": item.id,
                "category": item.category,
                "action": item.action,
                "detail": item.detail,
                "status": item.status,
                "created_at": item.created_at.isoformat(),
            }
            for item in entries
        ]
    finally:
        session.close()
