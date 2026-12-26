from datetime import datetime, timedelta, timezone
import asyncio

from fastapi.testclient import TestClient

from backend.app.ai.tools.registry import execute_tool
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, init_database
from backend.app.main import app
from backend.app.models.approval import PendingApproval
from backend.app.services import approval_service
from backend.app.services.audit_service import list_activity, log_activity

init_database()
client = TestClient(app)


def test_unauthorized_requests_and_session_unlock():
    previous_token = settings.api_token
    settings.api_token = "super-secret-phase-a-token"
    try:
        # Health and auth status remain accessible
        assert client.get("/api/health").status_code == 200
        auth_status = client.get("/api/auth/status")
        assert auth_status.status_code == 200
        assert auth_status.json()["auth_required"] is True
        assert auth_status.json()["authenticated"] is False

        # Protected endpoints reject unauthorized requests
        assert client.get("/api/status").status_code == 401
        assert client.get("/api/logs").status_code == 401

        # Wrong token rejected
        bad_login = client.post("/api/auth/session", json={"token": "wrong-token"})
        assert bad_login.status_code == 401

        # Valid token sets HttpOnly cookie and unlocks protected endpoints
        good_login = client.post(
            "/api/auth/session",
            json={"token": "super-secret-phase-a-token"},
        )
        assert good_login.status_code == 200
        csrf_cookie = client.cookies.get("jarvis_csrf")
        assert client.get("/api/status").status_code == 200

        # Logout clears session
        logout_res = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
        assert logout_res.status_code == 200
        assert client.get("/api/status").status_code == 401
    finally:
        settings.api_token = previous_token


def test_ai_tool_call_requires_approval_and_never_executes_directly(monkeypatch):
    executed = []
    monkeypatch.setattr(
        approval_service,
        "run_desktop_action",
        lambda action, value="": executed.append((action, value)) or {"status": "opened"},
    )
    previous_auto = settings.automation_enabled
    settings.automation_enabled = True
    try:
        result = asyncio.run(
            execute_tool("run_desktop_action", {"action": "open_app", "value": "notepad"})
        )
        assert result["status"] == "approval_required"
        assert result["approval"]["action"] == "open_app"
        assert result["approval"]["value"] == "notepad"
        assert executed == []
    finally:
        settings.automation_enabled = previous_auto


def test_approval_single_use_and_argument_tampering_and_rejection(monkeypatch):
    executed = []
    monkeypatch.setattr(
        approval_service,
        "run_desktop_action",
        lambda action, value="": executed.append((action, value)) or {"action": action, "status": "opened"},
    )
    previous_auto = settings.automation_enabled
    settings.automation_enabled = True
    try:
        # 1. Create pending approval via /api/automation
        req = client.post("/api/automation", json={"action": "open_app", "value": "notepad"})
        assert req.status_code == 200
        assert req.json()["status"] == "approval_required"
        approval_id = req.json()["approval"]["id"]
        assert executed == []

        # 2. Tampered arguments must be rejected and invalidate approval
        tampered = client.post(
            f"/api/approvals/{approval_id}/approve",
            json={"action": "open_app", "value": "powershell"},
        )
        assert tampered.status_code == 403
        assert executed == []

        # 3. Reusing the invalidated approval must fail
        reused_after_tamper = client.post(f"/api/approvals/{approval_id}/approve")
        assert reused_after_tamper.status_code == 403
        assert executed == []

        # 4. Valid single-use approval executes once, then blocks reuse
        req2 = client.post("/api/automation", json={"action": "open_app", "value": "notepad"})
        approval_id_2 = req2.json()["approval"]["id"]
        approved = client.post(
            f"/api/approvals/{approval_id_2}/approve",
            json={"action": "open_app", "value": "notepad"},
        )
        assert approved.status_code == 200
        assert executed == [("open_app", "notepad")]

        reused = client.post(f"/api/approvals/{approval_id_2}/approve")
        assert reused.status_code == 403
        assert len(executed) == 1

        # 5. Rejected action never executes
        req3 = client.post("/api/automation", json={"action": "open_app", "value": "calculator"})
        approval_id_3 = req3.json()["approval"]["id"]
        rejected = client.post(f"/api/approvals/{approval_id_3}/reject", json={"reason": "No"})
        assert rejected.status_code == 200
        assert rejected.json()["status"] == "rejected"
        after_reject = client.post(f"/api/approvals/{approval_id_3}/approve")
        assert after_reject.status_code == 403
        assert len(executed) == 1
    finally:
        settings.automation_enabled = previous_auto


def test_expired_approval_cannot_execute(monkeypatch):
    executed = []
    monkeypatch.setattr(
        approval_service,
        "run_desktop_action",
        lambda action, value="": executed.append((action, value)) or {"status": "opened"},
    )
    previous_auto = settings.automation_enabled
    settings.automation_enabled = True
    try:
        pending = approval_service.create_pending_approval("open_app", "notepad", source="test")
        approval_id = pending["id"]
        with SessionLocal() as session:
            row = session.get(PendingApproval, approval_id)
            row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            session.commit()

        res = client.post(f"/api/approvals/{approval_id}/approve")
        assert res.status_code == 403
        assert "expired" in res.json()["detail"].lower()
        assert executed == []
    finally:
        settings.automation_enabled = previous_auto


def test_audit_log_scrubs_secrets():
    log_activity("security", "test_scrub", "Bearer sk-1234567890abcdefghijklmnop")
    logs = list_activity(5)
    assert any("[REDACTED]" in entry["detail"] for entry in logs)
    assert not any("sk-1234567890" in entry["detail"] for entry in logs)
