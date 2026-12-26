from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import init_database
from backend.app.ai.service import ai_service


init_database()
client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["name"] == "JARVIS"


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_status():
    response = client.get("/api/status")
    assert response.status_code == 200
    assert response.json()["phase"] == 2
    assert response.json()["backend"] == "online"


def test_chat():
    previous_provider = ai_service.provider
    ai_service.provider = None
    try:
        response = client.post("/api/chat", json={"text": "Hello"})
    finally:
        ai_service.provider = previous_provider
    assert response.status_code == 503
    assert "AI provider is not configured" in response.json()["detail"]


def test_conversation_crud():
    created = client.post("/api/conversations", json={"title": "Test chat"})
    assert created.status_code == 200
    conversation_id = created.json()["id"]

    listed = client.get("/api/conversations")
    assert listed.status_code == 200
    assert any(
        item["id"] == conversation_id
        for item in listed.json()["conversations"]
    )

    detail = client.get(f"/api/conversations/{conversation_id}")
    assert detail.status_code == 200
    assert detail.json()["title"] == "Test chat"

    deleted = client.delete(f"/api/conversations/{conversation_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_memory_crud():
    created = client.post(
        "/api/memory",
        json={"key": "favorite color", "content": "Rohan prefers cyan."},
    )
    assert created.status_code == 200
    memory_id = created.json()["id"]

    listed = client.get("/api/memory?q=favorite")
    assert listed.status_code == 200
    assert any(item["id"] == memory_id for item in listed.json()["memories"])

    deleted = client.delete(f"/api/memory/{memory_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_document_crud():
    created = client.post(
        "/api/documents",
        json={"name": "notes.txt", "content": "JARVIS project notes", "media_type": "text/plain"},
    )
    assert created.status_code == 200
    document_id = created.json()["id"]

    detail = client.get(f"/api/documents/{document_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "notes.txt"

    deleted = client.delete(f"/api/documents/{document_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_desktop_automation_is_disabled_by_default():
    response = client.post(
        "/api/automation",
        json={"action": "open_app", "value": "notepad"},
    )
    assert response.status_code == 403


class CapturingProvider:
    def __init__(self):
        self.messages = None

    async def generate(self, messages):
        self.messages = messages
        return "I am JARVIS."


def test_central_system_prompt_is_added_once_before_conversation():
    provider = CapturingProvider()
    previous_provider = ai_service.provider
    ai_service.provider = provider
    try:
        result = __import__("asyncio").run(
            ai_service.generate([
                {"role": "system", "content": ai_service.system_prompt},
                {"role": "user", "content": "Who are you?"},
            ])
        )
    finally:
        ai_service.provider = previous_provider

    assert result == "I am JARVIS."
    assert provider.messages[0] == {
        "role": "system",
        "content": ai_service.system_prompt,
    }
    assert sum(
        1
        for message in provider.messages
        if message.get("role") == "system"
        and message.get("content") == ai_service.system_prompt
    ) == 1
    assert provider.messages[-1] == {"role": "user", "content": "Who are you?"}


def test_rest_chat_uses_central_prompt_and_preserves_history():
    provider = CapturingProvider()
    previous_provider = ai_service.provider
    ai_service.provider = provider
    try:
        created = client.post("/api/conversations", json={"title": "Identity test"})
        conversation_id = created.json()["id"]
        first = client.post(
            "/api/chat",
            json={"text": "Remember that my project is JARVIS.", "conversation_id": conversation_id},
        )
        second = client.post(
            "/api/chat",
            json={"text": "Who are you?", "conversation_id": conversation_id},
        )
    finally:
        ai_service.provider = previous_provider

    assert first.status_code == 200
    assert second.status_code == 200
    detail = client.get(f"/api/conversations/{conversation_id}")
    assert detail.status_code == 200
    assert len(detail.json()["messages"]) == 4
    assert provider.messages[0]["role"] == "system"
    assert provider.messages[0]["content"] == ai_service.system_prompt
    assert any(message["role"] == "user" for message in provider.messages)
    assert any(message["role"] == "assistant" for message in provider.messages)


def test_websocket_chat_uses_central_prompt():
    provider = CapturingProvider()
    previous_provider = ai_service.provider
    ai_service.provider = provider
    try:
        with client.websocket_connect("/ws") as websocket:
            connection = websocket.receive_json()
            websocket.send_json({"text": "Who are you?"})
            response = websocket.receive_json()
    finally:
        ai_service.provider = previous_provider

    assert connection["type"] == "connection"
    assert response["type"] == "message"
    assert response["content"] == "I am JARVIS."
    assert provider.messages[0] == {
        "role": "system",
        "content": ai_service.system_prompt,
    }


def test_system_telemetry_endpoint():
    response = client.get("/api/system/telemetry")
    assert response.status_code == 200
    data = response.json()
    assert "cpu" in data
    assert "memory" in data
    assert "disk" in data
    assert "top_processes" in data


def test_document_upload_endpoint():
    response = client.post(
        "/api/documents/upload",
        files={"file": ("architecture.md", b"# JARVIS Architecture\nHybrid RAG memory.", "text/markdown")},
    )
    assert response.status_code == 200
    doc = response.json()
    assert doc["name"] == "architecture.md"
    assert "Hybrid RAG memory" in doc["content"]

    deleted = client.delete(f"/api/documents/{doc['id']}")
    assert deleted.status_code == 200


def test_tasks_crud():
    created = client.post(
        "/api/tasks",
        json={"title": "Check server telemetry", "notes": "Daily check", "due_in_minutes": 15},
    )
    assert created.status_code == 200
    task_id = created.json()["id"]
    assert created.json()["status"] == "pending"

    listed = client.get("/api/tasks")
    assert listed.status_code == 200
    assert any(t["id"] == task_id for t in listed.json()["tasks"])

    updated = client.patch(f"/api/tasks/{task_id}", json={"status": "completed"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "completed"

    deleted = client.delete(f"/api/tasks/{task_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


class ToolCallingProvider:
    def __init__(self):
        self.calls = 0

    async def generate(self, messages):
        return "Telemetry checked."

    async def generate_with_tools(self, messages, tools=None):
        self.calls += 1
        if self.calls == 1:
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": "get_system_telemetry", "arguments": "{}"},
                    }
                ],
            }
        return {"content": "System telemetry looks healthy.", "tool_calls": []}


def test_agentic_tool_calling_loop():
    provider = ToolCallingProvider()
    previous_provider = ai_service.provider
    ai_service.provider = provider
    try:
        response = client.post("/api/chat", json={"text": "Check system telemetry"})
    finally:
        ai_service.provider = previous_provider

    assert response.status_code == 200
    assert response.json()["content"] == "System telemetry looks healthy."
    assert provider.calls == 2


def test_memory_secret_guard_and_update():
    blocked = client.post(
        "/api/memory",
        json={"key": "api key", "content": "sk-1234567890abcdefghijklmnop"},
    )
    assert blocked.status_code == 400

    created = client.post(
        "/api/memory",
        json={"key": "editor", "content": "User uses VS Code.", "expires_in_days": 30},
    )
    assert created.status_code == 200
    mem_id = created.json()["id"]
    assert created.json()["expires_at"] is not None

    updated = client.patch(
        f"/api/memory/{mem_id}",
        json={"content": "User prefers VS Code Dark+."},
    )
    assert updated.status_code == 200
    assert updated.json()["content"] == "User prefers VS Code Dark+."

    client.delete(f"/api/memory/{mem_id}")


def test_logs_settings_and_export_endpoints():
    logs_res = client.get("/api/logs")
    assert logs_res.status_code == 200
    assert "logs" in logs_res.json()

    settings_res = client.get("/api/settings/summary")
    assert settings_res.status_code == 200
    assert "database_engine" in settings_res.json()

    export_res = client.get("/api/export")
    assert export_res.status_code == 200
    data = export_res.json()
    assert "conversations" in data
    assert "memories" in data
    assert "tasks" in data
