from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from html import unescape
from urllib.parse import urlparse
import re

import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.app.automation.desktop import run_desktop_action
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.memory.store import rank_entries_hybrid
from backend.app.models.pending_modules import DocumentEntry, MemoryEntry


@contextmanager
def session_scope() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{12,}\b"),
    re.compile(r"(?i)\b(password|passwd|api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*\S{6,}"),
]


def _guard_sensitive_memory(text: str) -> None:
    for pattern in SECRET_PATTERNS:
        if pattern.search(text):
            raise ValueError(
                "Refusing to store potential password, API key, or secret in long-term memory."
            )


def create_memory(
    key: str,
    content: str,
    expires_in_days: int | None = None,
    category: str = "note",
) -> dict:
    clean_key = key.strip()[:200]
    clean_content = content.strip()
    clean_category = (category or "note").strip().lower()[:50]
    _guard_sensitive_memory(f"{clean_key}\n{clean_content}")
    expires_at = (
        datetime.now(timezone.utc) + timedelta(days=max(1, expires_in_days))
        if expires_in_days is not None
        else None
    )
    with session_scope() as session:
        existing = (
            session.query(MemoryEntry)
            .filter(
                MemoryEntry.key == clean_key,
                MemoryEntry.content == clean_content,
            )
            .first()
        )
        if existing is not None:
            result = serialize_memory(existing)
            result["duplicate"] = True
            return result
        item = MemoryEntry(
            key=clean_key,
            category=clean_category,
            content=clean_content,
            expires_at=expires_at,
        )
        session.add(item)
        session.flush()
        return serialize_memory(item)


def update_memory(
    memory_id: str,
    key: str | None = None,
    content: str | None = None,
    expires_in_days: int | None = None,
    category: str | None = None,
) -> dict | None:
    combined = f"{key or ''}\n{content or ''}"
    _guard_sensitive_memory(combined)
    with session_scope() as session:
        item = session.get(MemoryEntry, memory_id)
        if item is None:
            return None
        if key is not None and key.strip():
            item.key = key.strip()[:200]
        if content is not None and content.strip():
            item.content = content.strip()
        if category is not None and category.strip():
            item.category = category.strip().lower()[:50]
        if expires_in_days is not None:
            item.expires_at = (
                datetime.now(timezone.utc) + timedelta(days=max(1, expires_in_days))
                if expires_in_days > 0
                else None
            )
        session.flush()
        return serialize_memory(item)


def list_memories(query: str | None = None) -> list[dict]:
    now = datetime.now(timezone.utc)
    with session_scope() as session:
        memories = (
            session.query(MemoryEntry)
            .order_by(MemoryEntry.created_at.desc())
            .limit(250)
            .all()
        )
        active = []
        for item in memories:
            exp = item.expires_at
            if exp is not None:
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp <= now:
                    continue
            active.append(serialize_memory(item))
        if query and query.strip():
            return rank_entries_hybrid(query, active, ("key", "content"), limit=20)
        return active[:100]


def delete_memory(memory_id: str) -> bool:
    with session_scope() as session:
        item = session.get(MemoryEntry, memory_id)
        if item is None:
            return False
        session.delete(item)
        return True


def serialize_memory(item: MemoryEntry) -> dict:
    return {
        "id": item.id,
        "key": item.key,
        "category": item.category,
        "content": item.content,
        "expires_at": item.expires_at.isoformat() if item.expires_at else None,
        "created_at": item.created_at.isoformat(),
    }


def create_document(name: str, content: str, media_type: str = "text/plain") -> dict:
    with session_scope() as session:
        item = DocumentEntry(
            name=name.strip()[:300] or "Untitled",
            content=content.strip(),
            media_type=media_type[:100],
        )
        session.add(item)
        session.flush()
        return serialize_document(item)


def list_documents(query: str | None = None) -> list[dict]:
    with session_scope() as session:
        documents = (
            session.query(DocumentEntry)
            .order_by(DocumentEntry.created_at.desc())
            .limit(250)
            .all()
        )
        serialized = [serialize_document(item) for item in documents]
        if query and query.strip():
            return rank_entries_hybrid(query, serialized, ("name", "content"), limit=20)
        return serialized[:100]


def get_document(document_id: str) -> dict | None:
    with session_scope() as session:
        item = session.get(DocumentEntry, document_id)
        return serialize_document(item) if item else None


def delete_document(document_id: str) -> bool:
    with session_scope() as session:
        item = session.get(DocumentEntry, document_id)
        if item is None:
            return False
        session.delete(item)
        return True


def serialize_document(item: DocumentEntry) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "media_type": item.media_type,
        "content": item.content,
        "created_at": item.created_at.isoformat(),
    }


async def research(query: str, limit: int = 5) -> dict:
    from backend.app.web_research.engine import web_research

    return await web_research(query=query, limit=limit, fetch_pages=True)
