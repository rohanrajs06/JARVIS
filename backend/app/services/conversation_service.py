from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.models.conversation import Conversation, ConversationMessage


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


def create_conversation(title: str = "New conversation") -> dict:
    with session_scope() as session:
        conversation = Conversation(title=title[:200])
        session.add(conversation)
        session.flush()
        return {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            "message_count": 0,
        }


def list_conversations() -> list[dict]:
    with session_scope() as session:
        conversations = session.query(Conversation).order_by(Conversation.updated_at.desc()).all()
        return [
            {
                "id": item.id,
                "title": item.title,
                "created_at": item.created_at.isoformat(),
                "updated_at": item.updated_at.isoformat(),
                "message_count": len(item.messages),
            }
            for item in conversations
        ]


def get_conversation(conversation_id: str) -> dict | None:
    with session_scope() as session:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            return None
        return {
            "id": conversation.id,
            "title": conversation.title,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
            "messages": [
                {
                    "id": message.id,
                    "role": message.role,
                    "content": message.content,
                    "sequence": message.sequence,
                    "created_at": message.created_at.isoformat(),
                }
                for message in conversation.messages
            ],
        }


def append_message(conversation_id: str, role: str, content: str) -> dict:
    with session_scope() as session:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            raise LookupError("Conversation not found")
        sequence = len(conversation.messages) + 1
        message = ConversationMessage(
            conversation_id=conversation_id,
            role=role,
            content=content,
            sequence=sequence,
        )
        session.add(message)
        session.flush()
        if role == "user" and sequence == 1:
            conversation.title = content[:200]
        return {
            "id": message.id,
            "conversation_id": message.conversation_id,
            "role": message.role,
            "content": message.content,
            "sequence": message.sequence,
            "created_at": message.created_at.isoformat(),
        }


def get_context(conversation_id: str, limit: int) -> list[dict[str, str]]:
    with session_scope() as session:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            return []
        messages = conversation.messages[-limit:]
        return [{"role": message.role, "content": message.content} for message in messages]


def delete_conversation(conversation_id: str) -> bool:
    with session_scope() as session:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            return False
        session.delete(conversation)
        return True
