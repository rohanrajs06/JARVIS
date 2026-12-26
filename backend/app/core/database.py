from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.app.core.config import settings


class Base(DeclarativeBase):
    pass


database_url = settings.database_url
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_database() -> None:
    if database_url.startswith("sqlite"):
        db_path = database_url.replace("sqlite:///./", "")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    from backend.app.models.conversation import Conversation, ConversationMessage
    from backend.app.models.pending_modules import MemoryEntry, DocumentEntry
    from backend.app.models.task import TaskItem
    from backend.app.models.audit import AuditLog
    from backend.app.models.approval import PendingApproval
    Base.metadata.create_all(bind=engine)
    if database_url.startswith("sqlite"):
        with engine.begin() as conn:
            cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(memory_entries)")).fetchall()
            }
            if "expires_at" not in cols:
                conn.execute(text("ALTER TABLE memory_entries ADD COLUMN expires_at DATETIME"))
            if "category" not in cols:
                conn.execute(text("ALTER TABLE memory_entries ADD COLUMN category VARCHAR(50) DEFAULT 'note' NOT NULL"))
            task_cols = {
                row[1]
                for row in conn.execute(text("PRAGMA table_info(tasks)")).fetchall()
            }
            if "recurrence_minutes" not in task_cols:
                conn.execute(text("ALTER TABLE tasks ADD COLUMN recurrence_minutes INTEGER"))
