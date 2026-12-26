import asyncio
from datetime import datetime, timedelta, timezone

from backend.app.models.task import TaskItem
from backend.app.services.pending_modules import session_scope


def serialize_task(item: TaskItem) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "notes": item.notes,
        "due_at": item.due_at.isoformat() if item.due_at else None,
        "recurrence_minutes": item.recurrence_minutes,
        "status": item.status,
        "created_at": item.created_at.isoformat(),
    }


def create_task(
    title: str,
    notes: str = "",
    due_in_minutes: int | None = None,
    due_at_iso: str | None = None,
    recurrence_minutes: int | None = None,
) -> dict:
    due_at: datetime | None = None
    if due_in_minutes is not None:
        due_at = datetime.now(timezone.utc) + timedelta(minutes=max(0, due_in_minutes))
    elif due_at_iso:
        parsed = datetime.fromisoformat(due_at_iso.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        due_at = parsed

    with session_scope() as session:
        item = TaskItem(
            title=title.strip()[:200],
            notes=notes.strip()[:2000],
            due_at=due_at,
            recurrence_minutes=recurrence_minutes,
            status="pending",
        )
        session.add(item)
        session.flush()
        return serialize_task(item)


def list_tasks(status: str | None = None) -> list[dict]:
    with session_scope() as session:
        query = session.query(TaskItem)
        if status:
            query = query.filter(TaskItem.status == status)
        items = query.order_by(TaskItem.created_at.desc()).limit(100).all()
        return [serialize_task(item) for item in items]


def update_task(
    task_id: str,
    status: str | None = None,
    title: str | None = None,
    notes: str | None = None,
    recurrence_minutes: int | None = None,
) -> dict | None:
    with session_scope() as session:
        item = session.get(TaskItem, task_id)
        if item is None:
            return None
        if status is not None:
            item.status = status
        if title is not None and title.strip():
            item.title = title.strip()[:200]
        if notes is not None:
            item.notes = notes.strip()[:2000]
        if recurrence_minutes is not None:
            item.recurrence_minutes = recurrence_minutes if recurrence_minutes > 0 else None
        session.flush()
        return serialize_task(item)


def update_task_status(task_id: str, status: str) -> dict | None:
    return update_task(task_id, status=status)


def delete_task(task_id: str) -> bool:
    with session_scope() as session:
        item = session.get(TaskItem, task_id)
        if item is None:
            return False
        session.delete(item)
        return True


def pop_due_tasks() -> list[dict]:
    now = datetime.now(timezone.utc)
    due_items: list[dict] = []
    with session_scope() as session:
        pending = (
            session.query(TaskItem)
            .filter(TaskItem.status == "pending", TaskItem.due_at.isnot(None))
            .all()
        )
        for item in pending:
            item_due = item.due_at
            if item_due is not None:
                if item_due.tzinfo is None:
                    item_due = item_due.replace(tzinfo=timezone.utc)
                if item_due <= now:
                    if item.recurrence_minutes and item.recurrence_minutes > 0:
                        item.due_at = now + timedelta(minutes=item.recurrence_minutes)
                        item.status = "pending"
                    else:
                        item.status = "triggered"
                    due_items.append(serialize_task(item))
    return due_items


async def task_scheduler_loop(broadcast_fn) -> None:
    """Background loop that checks for due tasks and pushes alerts to connected clients."""
    while True:
        try:
            for task in pop_due_tasks():
                await broadcast_fn(
                    {
                        "type": "task_alert",
                        "task": task,
                        "message": f"Reminder: {task['title']}",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
        except Exception:
            pass
        await asyncio.sleep(5)
