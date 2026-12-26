from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import platform
from urllib.parse import urlparse

from sqlalchemy import update

from backend.app.automation.desktop import (
    ALLOWED_WINDOWS_APPS,
    MEDIA_VIRTUAL_KEYS,
    run_desktop_action,
)
from backend.app.core.config import settings
from backend.app.models.approval import PendingApproval
from backend.app.services.audit_service import log_activity
from backend.app.services.pending_modules import session_scope

DEFAULT_APPROVAL_TTL_SECONDS = 120


def compute_args_hash(action: str, value: str) -> str:
    canonical = json.dumps(
        {"action": action.strip().lower(), "value": value.strip()},
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_automation_args(action: str, value: str) -> tuple[str, str]:
    """Validate automation action and arguments before creating a pending approval."""
    clean_action = action.strip().lower()
    clean_value = value.strip()

    if clean_action == "open_url":
        parsed = urlparse(clean_value)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("Only http(s) URLs are allowed")
        return clean_action, clean_value

    if clean_action == "open_folder":
        if platform.system() != "Windows":
            raise PermissionError("Folder automation is currently limited to Windows")
        folder = os.path.abspath(os.path.expandvars(clean_value))
        if not os.path.isdir(folder):
            raise ValueError("Folder does not exist")
        return clean_action, folder

    if clean_action == "open_app":
        if platform.system() != "Windows" or clean_value.lower() not in ALLOWED_WINDOWS_APPS:
            raise ValueError("App is not supported")
        return clean_action, clean_value.lower()

    if clean_action == "media_control":
        if clean_value.lower() not in MEDIA_VIRTUAL_KEYS:
            raise ValueError(
                f"Unsupported media control '{clean_value}'. Allowed: {', '.join(MEDIA_VIRTUAL_KEYS)}"
            )
        return clean_action, clean_value.lower()

    if clean_action in {"set_clipboard", "get_clipboard"}:
        if platform.system() != "Windows":
            raise PermissionError("Clipboard automation is currently limited to Windows")
        return clean_action, clean_value

    if clean_action == "search_files":
        parts = clean_value.split("|", 1)
        folder = os.path.abspath(os.path.expandvars(parts[0].strip()))
        if not os.path.isdir(folder):
            raise ValueError("Folder does not exist")
        return clean_action, clean_value

    raise ValueError("Unsupported desktop action")


def serialize_approval(item: PendingApproval) -> dict:
    return {
        "id": item.id,
        "action": item.action,
        "value": item.value,
        "source": item.source,
        "status": item.status,
        "result": json.loads(item.result_json) if item.result_json else None,
        "expires_at": item.expires_at.isoformat(),
        "created_at": item.created_at.isoformat(),
        "decided_at": item.decided_at.isoformat() if item.decided_at else None,
    }


def create_pending_approval(
    action: str,
    value: str = "",
    source: str = "ai",
    ttl_seconds: int = DEFAULT_APPROVAL_TTL_SECONDS,
) -> dict:
    if not settings.automation_enabled:
        raise PermissionError("Desktop automation is disabled")

    clean_action, clean_value = validate_automation_args(action, value)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=max(5, ttl_seconds))
    args_hash = compute_args_hash(clean_action, clean_value)

    with session_scope() as session:
        item = PendingApproval(
            action=clean_action,
            value=clean_value,
            args_hash=args_hash,
            source=source[:20],
            status="pending",
            expires_at=expires_at,
        )
        session.add(item)
        session.flush()
        serialized = serialize_approval(item)

    log_activity("approval", f"requested:{clean_action}", clean_value, status="pending")
    return serialized


def list_approvals(status: str | None = None, limit: int = 30) -> list[dict]:
    now = datetime.now(timezone.utc)
    with session_scope() as session:
        query = session.query(PendingApproval)
        if status:
            query = query.filter(PendingApproval.status == status)
        items = query.order_by(PendingApproval.created_at.desc()).limit(limit).all()
        result = []
        for item in items:
            exp = item.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if item.status == "pending" and exp <= now:
                item.status = "expired"
                item.decided_at = now
            result.append(serialize_approval(item))
        return result


def approve_and_execute(
    approval_id: str,
    expected_action: str | None = None,
    expected_value: str | None = None,
) -> dict:
    if not settings.automation_enabled:
        raise PermissionError("Desktop automation is disabled")

    now = datetime.now(timezone.utc)
    error_to_raise: str | None = None
    audit_event: tuple[str, str, str, str] | None = None
    action_to_run = ""
    value_to_run = ""

    with session_scope() as session:
        item = session.get(PendingApproval, approval_id)
        if item is None:
            raise LookupError("Approval request not found")

        if item.status != "pending":
            audit_event = ("approval", f"reuse_blocked:{item.action}", approval_id, "denied")
            error_to_raise = f"Approval is no longer pending (status: {item.status})"
        else:
            exp = item.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= now:
                item.status = "expired"
                item.decided_at = now
                audit_event = ("approval", f"expired:{item.action}", approval_id, "expired")
                error_to_raise = "Approval request has expired"
            else:
                check_action = expected_action if expected_action is not None else item.action
                check_value = expected_value if expected_value is not None else item.value
                supplied_hash = compute_args_hash(check_action, check_value)
                if not hmac.compare_digest(supplied_hash, item.args_hash):
                    item.status = "rejected"
                    item.decided_at = now
                    audit_event = ("approval", f"tamper_blocked:{item.action}", approval_id, "denied")
                    error_to_raise = "Approval arguments do not match original request"
                else:
                    # Atomic single-use transition to prevent concurrent execution
                    stmt = (
                        update(PendingApproval)
                        .where(
                            PendingApproval.id == approval_id,
                            PendingApproval.status == "pending",
                        )
                        .values(status="executed", decided_at=now)
                    )
                    res = session.execute(stmt)
                    if res.rowcount != 1:
                        audit_event = ("approval", f"concurrent_blocked:{item.action}", approval_id, "denied")
                        error_to_raise = "Approval already consumed concurrently"
                    else:
                        action_to_run = item.action
                        value_to_run = item.value

    if error_to_raise is not None:
        if audit_event is not None:
            log_activity(*audit_event)
        raise PermissionError(error_to_raise)

    exec_result = run_desktop_action(action_to_run, value_to_run)

    with session_scope() as session:
        item = session.get(PendingApproval, approval_id)
        if item is not None:
            item.result_json = json.dumps(exec_result)
            session.flush()
            serialized = serialize_approval(item)
        else:
            serialized = {}

    log_activity("automation", f"approved_executed:{action_to_run}", value_to_run, status="success")
    return {"approval": serialized, "result": exec_result}


def reject_approval(approval_id: str, reason: str = "Rejected by user") -> dict:
    now = datetime.now(timezone.utc)
    with session_scope() as session:
        item = session.get(PendingApproval, approval_id)
        if item is None:
            raise LookupError("Approval request not found")
        if item.status != "pending":
            raise PermissionError(f"Approval is already {item.status}")
        item.status = "rejected"
        item.decided_at = now
        item.result_json = json.dumps({"reason": reason})
        session.flush()
        serialized = serialize_approval(item)

    log_activity("approval", f"rejected:{serialized['action']}", reason, status="rejected")
    return serialized


def cancel_approval(approval_id: str) -> dict:
    now = datetime.now(timezone.utc)
    with session_scope() as session:
        item = session.get(PendingApproval, approval_id)
        if item is None:
            raise LookupError("Approval request not found")
        if item.status != "pending":
            raise PermissionError(f"Approval is already {item.status}")
        item.status = "cancelled"
        item.decided_at = now
        session.flush()
        serialized = serialize_approval(item)

    log_activity("approval", f"cancelled:{serialized['action']}", approval_id, status="cancelled")
    return serialized
