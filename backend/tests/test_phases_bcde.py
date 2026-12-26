from fastapi.testclient import TestClient

from backend.app.ai.orchestrator import (
    build_task_plan,
    detect_intent,
    summarize_context_if_needed,
)
from backend.app.ai.service import ai_service
from backend.app.core.database import init_database
from backend.app.main import app

init_database()
client = TestClient(app)


def test_orchestrator_intent_plan_and_context_summarization():
    assert detect_intent("Open vscode for me") == "automation_request"
    assert detect_intent("Remind me in 10 minutes") == "reminder"
    assert detect_intent("Search the web for FastAPI") == "web_research"
    assert len(build_task_plan("web_research", "Search FastAPI")) >= 2

    long_history = [{"role": "user", "content": f"msg {i}"} for i in range(30)]
    condensed = summarize_context_if_needed(long_history, max_messages=10)
    assert len(condensed) < len(long_history)
    assert condensed[0]["role"] == "system"
    assert "Earlier conversation summary" in condensed[0]["content"]


def test_provider_switch_to_ollama_and_cloud_info():
    prev_provider = ai_service.provider
    prev_mode = ai_service.provider_mode
    prev_model = ai_service.active_model
    prev_url = ai_service.active_base_url
    try:
        switched = client.post(
            "/api/ai/provider/switch",
            json={"mode": "ollama", "model": "qwen3:4b"},
        )
        assert switched.status_code == 200
        assert switched.json()["mode"] == "ollama"
        assert switched.json()["model"] == "qwen3:4b"

        info = client.get("/api/ai/provider")
        assert info.status_code == 200
        assert info.json()["mode"] == "ollama"
    finally:
        ai_service.provider = prev_provider
        ai_service.provider_mode = prev_mode
        ai_service.active_model = prev_model
        ai_service.active_base_url = prev_url


def test_ollama_status_endpoint_handles_unreachable_host():
    res = client.get("/api/ai/ollama/status?host=http://127.0.0.1:19999")
    assert res.status_code == 200
    data = res.json()
    assert data["running"] is False
    assert data["models"] == []


def test_memory_categories_and_duplicate_detection():
    first = client.post(
        "/api/memory",
        json={"key": "ide", "content": "Rohan uses VS Code.", "category": "preference"},
    )
    assert first.status_code == 200
    assert first.json()["category"] == "preference"
    mem_id = first.json()["id"]

    duplicate = client.post(
        "/api/memory",
        json={"key": "ide", "content": "Rohan uses VS Code.", "category": "preference"},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["id"] == mem_id
    assert duplicate.json().get("duplicate") is True

    client.delete(f"/api/memory/{mem_id}")
