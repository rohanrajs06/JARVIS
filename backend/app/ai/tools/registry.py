import json

from backend.app.services.approval_service import create_pending_approval
from backend.app.services.audit_service import log_activity
from backend.app.services.pending_modules import (
    create_memory,
    list_documents,
    list_memories,
    research,
)
from backend.app.system.telemetry import get_system_telemetry, get_top_processes
from backend.app.tasks.scheduler import create_task, list_tasks

TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_system_telemetry",
            "description": "Get live CPU, RAM, disk, battery, network, and OS telemetry for this computer.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_top_processes",
            "description": "List top running processes sorted by memory usage.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Number of processes to return (1-25).", "default": 8}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_research",
            "description": "Search the web for public information, facts, documentation, or current topics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query."},
                    "limit": {"type": "integer", "description": "Max results (1-10).", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_memory",
            "description": "Save an important personal fact, preference, or note to long-term memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Short topic or label for the memory."},
                    "content": {"type": "string", "description": "The fact or note to remember."},
                },
                "required": ["key", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_memory",
            "description": "Search saved long-term memories by topic or keywords.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Search uploaded documents (PDF, DOCX, TXT, etc.) for relevant content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keywords or question to search in documents."}
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_task_reminder",
            "description": "Create a task or timed reminder that will alert the user when due.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short title of the task or reminder."},
                    "notes": {"type": "string", "description": "Optional details.", "default": ""},
                    "due_in_minutes": {"type": "integer", "description": "Optional minutes from now until due."},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "List pending, triggered, or completed tasks and reminders.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "description": "Optional filter: pending, triggered, or completed."}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_desktop_action",
            "description": (
                "Execute an allowlisted desktop action on Windows when automation is enabled and user requested it: "
                "open_app (notepad, calculator, explorer, terminal, powershell, cmd, vscode, chrome, edge, taskmgr, settings), "
                "open_url, open_folder, media_control (mute, volume_up, volume_down, play_pause, next_track, prev_track), "
                "set_clipboard, get_clipboard."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "description": "Action name."},
                    "value": {"type": "string", "description": "Action argument.", "default": ""},
                },
                "required": ["action"],
            },
        },
    },
]


async def execute_tool(name: str, raw_arguments: str | dict) -> dict:
    """Dispatch an AI tool call safely and return a JSON-serializable result."""
    try:
        args = json.loads(raw_arguments) if isinstance(raw_arguments, str) else (raw_arguments or {})
    except json.JSONDecodeError:
        return {"error": f"Invalid JSON arguments for tool '{name}'."}

    try:
        if name == "get_system_telemetry":
            return get_system_telemetry()
        if name == "get_top_processes":
            return {"processes": get_top_processes(int(args.get("limit", 8)))}
        if name == "web_research":
            return await research(str(args.get("query", "")), int(args.get("limit", 5)))
        if name == "save_memory":
            return create_memory(str(args.get("key", "")), str(args.get("content", "")))
        if name == "search_memory":
            return {"memories": list_memories(str(args.get("query", "")))}
        if name == "search_documents":
            docs = list_documents(str(args.get("query", "")))
            return {
                "documents": [
                    {"id": d["id"], "name": d["name"], "excerpt": d["content"][:2500]}
                    for d in docs[:5]
                ]
            }
        if name == "create_task_reminder":
            due = args.get("due_in_minutes")
            return create_task(
                title=str(args.get("title", "")),
                notes=str(args.get("notes", "")),
                due_in_minutes=int(due) if due is not None else None,
            )
        if name == "list_tasks":
            return {"tasks": list_tasks(args.get("status"))}
        if name == "run_desktop_action":
            pending = create_pending_approval(
                str(args.get("action", "")),
                str(args.get("value", "")),
                source="ai",
            )
            return {
                "status": "approval_required",
                "approval": pending,
                "message": (
                    f"Action '{pending['action']}' requires explicit user approval "
                    f"(approval_id: {pending['id']}). Do not claim it has executed yet."
                ),
            }
        return {"error": f"Unknown tool '{name}'."}
    except Exception as exc:
        log_activity("tool", name, str(exc), status="error")
        return {"error": str(exc)}
