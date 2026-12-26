from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from starlette.websockets import WebSocketDisconnect

from backend.app.core.config import settings, validate_startup_security
from backend.app.core.database import SessionLocal, init_database
from backend.app.file_intelligence.parser import sanitize_filename
from backend.app.main import app
from backend.app.models.task import TaskItem
from backend.app.services import approval_service
from backend.app.tasks.scheduler import create_task, delete_task, pop_due_tasks

init_database()
client = TestClient(app)


def test_production_mode_fails_closed_without_strong_token():
    prev_env = settings.environment
    prev_token = settings.api_token
    prev_cors = list(settings.cors_origins)
    try:
        settings.environment = "production"
        settings.api_token = ""
        with pytest.raises(RuntimeError, match="Production mode requires JARVIS_API_TOKEN"):
            validate_startup_security()

        settings.api_token = "short"
        with pytest.raises(RuntimeError, match="Production mode requires JARVIS_API_TOKEN"):
            validate_startup_security()

        settings.api_token = "a-very-strong-random-token-123456"
        settings.cors_origins = ["*"]
        with pytest.raises(RuntimeError, match="Wildcard CORS"):
            validate_startup_security()

        settings.cors_origins = ["http://127.0.0.1:5173"]
        validate_startup_security()
    finally:
        settings.environment = prev_env
        settings.api_token = prev_token
        settings.cors_origins = prev_cors


def test_csrf_and_origin_protection_on_cookie_sessions():
    prev_token = settings.api_token
    settings.api_token = "test-csrf-token-value-12345"
    try:
        login = client.post("/api/auth/session", json={"token": settings.api_token})
        assert login.status_code == 200
        csrf_cookie = client.cookies.get("jarvis_csrf")
        assert csrf_cookie

        # Cookie-authenticated POST without X-CSRF-Token must fail with 403
        no_csrf = client.post("/api/conversations", json={"title": "Blocked"})
        assert no_csrf.status_code == 403

        # Disallowed Origin must fail with 403
        bad_origin = client.post(
            "/api/conversations",
            json={"title": "Blocked"},
            headers={"X-CSRF-Token": csrf_cookie, "Origin": "https://evil.example.com"},
        )
        assert bad_origin.status_code == 403

        # Valid CSRF + allowed Origin succeeds
        ok = client.post(
            "/api/conversations",
            json={"title": "Allowed"},
            headers={"X-CSRF-Token": csrf_cookie, "Origin": "http://127.0.0.1:5173"},
        )
        assert ok.status_code == 200
        conv_id = ok.json()["id"]
        client.delete(
            f"/api/conversations/{conv_id}",
            headers={"X-CSRF-Token": csrf_cookie},
        )
        client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    finally:
        settings.api_token = prev_token


def test_websocket_rejects_bad_origin_and_query_string_token():
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"Origin": "https://evil.example.com"}):
            pass

    prev_token = settings.api_token
    settings.api_token = "ws-secret-token-123456"
    try:
        # Query-string token must NOT authorize WebSocket
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(f"/ws?token={settings.api_token}"):
                pass
    finally:
        settings.api_token = prev_token


def test_concurrent_approval_only_executes_once(monkeypatch):
    executed = []
    monkeypatch.setattr(
        approval_service,
        "run_desktop_action",
        lambda action, value="": executed.append((action, value)) or {"status": "opened"},
    )
    prev_auto = settings.automation_enabled
    settings.automation_enabled = True
    try:
        pending = approval_service.create_pending_approval("open_app", "notepad", source="test")
        approval_id = pending["id"]

        def attempt():
            try:
                return approval_service.approve_and_execute(approval_id, "open_app", "notepad")
            except PermissionError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))

        successes = [r for r in results if r is not None]
        assert len(successes) == 1
        assert len(executed) == 1
    finally:
        settings.automation_enabled = prev_auto


def test_xlsx_upload_safe_filename_and_summarize():
    assert sanitize_filename("../../etc/passwd\x00.txt") == "passwd.txt"

    wb = Workbook()
    ws = wb.active
    ws.title = "Metrics"
    ws.append(["Service", "Status"])
    ws.append(["JARVIS", "Online"])
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)

    res = client.post(
        "/api/documents/upload",
        files={
            "file": (
                "../../metrics.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 200
    doc = res.json()
    assert doc["name"] == "metrics.xlsx"
    assert "JARVIS | Online" in doc["content"]

    summary = client.post(f"/api/documents/{doc['id']}/summarize")
    assert summary.status_code == 200
    assert "summary" in summary.json()

    client.delete(f"/api/documents/{doc['id']}")


def test_recurring_task_reschedules_when_due():
    task = create_task("Recurring standup", due_in_minutes=1, recurrence_minutes=60)
    task_id = task["id"]
    try:
        with SessionLocal() as session:
            row = session.get(TaskItem, task_id)
            row.due_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            session.commit()

        triggered = pop_due_tasks()
        matched = [t for t in triggered if t["id"] == task_id]
        assert len(matched) == 1
        assert matched[0]["status"] == "pending"
        assert matched[0]["recurrence_minutes"] == 60
    finally:
        delete_task(task_id)


def test_ssrf_blocks_internal_and_unsafe_urls():
    from backend.app.web_research.engine import validate_public_http_url

    blocked_urls = [
        "http://localhost:8000/api/status",
        "http://127.0.0.1:8000/",
        "http://10.0.0.1/admin",
        "http://192.168.1.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]:8000/",
        "http://[fc00::1]/",
        "file:///C:/Windows/System32/drivers/etc/hosts",
        "ftp://example.com/file.txt",
        "http://internal.local/secret",
    ]
    for url in blocked_urls:
        with pytest.raises(ValueError):
            validate_public_http_url(url)


def test_ssrf_blocks_malicious_redirect():
    import asyncio
    import httpx
    from backend.app.web_research.engine import fetch_safe_page_excerpt

    class RedirectTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            return httpx.Response(
                302,
                headers={"Location": "http://127.0.0.1:8000/api/status"},
                request=request,
            )

    async def run():
        async with httpx.AsyncClient(transport=RedirectTransport(), follow_redirects=False) as c:
            with pytest.raises(ValueError):
                await fetch_safe_page_excerpt(c, "https://example.com/start")

    # Patch socket.getaddrinfo for example.com to a public IP so initial validation passes
    import socket
    orig = socket.getaddrinfo
    socket.getaddrinfo = lambda host, *args, **kwargs: (
        [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        if host == "example.com"
        else orig(host, *args, **kwargs)
    )
    try:
        asyncio.run(run())
    finally:
        socket.getaddrinfo = orig


def test_session_renew_and_empty_token_rejection():
    from backend.app.security.auth import verify_api_token

    prev_token = settings.api_token
    settings.api_token = ""
    assert verify_api_token("") is False
    assert verify_api_token("anything") is False

    settings.api_token = "renew-test-secret-token-123"
    try:
        login = client.post("/api/auth/session", json={"token": settings.api_token})
        assert login.status_code == 200
        csrf = client.cookies.get("jarvis_csrf")
        renew = client.post("/api/auth/renew", headers={"X-CSRF-Token": csrf})
        assert renew.status_code == 200
        assert renew.json()["renewed"] is True
        new_csrf = client.cookies.get("jarvis_csrf")
        client.post("/api/auth/logout", headers={"X-CSRF-Token": new_csrf})
    finally:
        settings.api_token = prev_token


def test_health_ready_and_invalid_document_rejection():
    ready = client.get("/api/health/ready")
    assert ready.status_code == 200
    data = ready.json()
    assert data["database"] == "connected"
    assert data["documents"] == "connected"
    assert data["approvals"] == "connected"
    assert data["ollama"] in {"connected", "unavailable"}

    bad_ext = client.post(
        "/api/documents/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    bad_pdf = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", b"not-a-valid-pdf", "application/pdf")},
    )
    assert bad_pdf.status_code == 400
