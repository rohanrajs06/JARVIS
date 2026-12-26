import hashlib
import hmac
import secrets
import time

from fastapi import Request

from backend.app.core.config import settings

SESSION_COOKIE_NAME = "jarvis_session"
CSRF_COOKIE_NAME = "jarvis_csrf"
_SESSION_SECRET = secrets.token_bytes(32)
_SESSION_TTL_SECONDS = 60 * 60 * 12


def generate_api_token() -> str:
    return secrets.token_urlsafe(32)


def issue_session_cookie_value() -> str:
    expires = int(time.time()) + _SESSION_TTL_SECONDS
    nonce = secrets.token_hex(12)
    payload = f"{expires}.{nonce}"
    sig = hmac.new(_SESSION_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def issue_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def verify_session_cookie_value(raw: str | None) -> bool:
    if not raw:
        return False
    parts = raw.split(".")
    if len(parts) != 3:
        return False
    expires_str, nonce, sig = parts
    if not expires_str.isdigit() or not nonce:
        return False
    if int(expires_str) < int(time.time()):
        return False
    payload = f"{expires_str}.{nonce}"
    expected = hmac.new(_SESSION_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


def verify_api_token(supplied: str | None) -> bool:
    if not settings.api_token or not settings.api_token.strip():
        return False
    if not supplied or not supplied.strip():
        return False
    return hmac.compare_digest(supplied.strip(), settings.api_token.strip())


def extract_bearer_or_header_token(headers) -> str | None:
    token = headers.get("x-jarvis-token")
    if token:
        return token.strip()
    authorization = headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def is_origin_allowed(origin: str | None) -> bool:
    if not origin:
        return True
    cleaned = origin.strip().rstrip("/")
    allowed = {o.strip().rstrip("/") for o in settings.cors_origins}
    return cleaned in allowed


def is_request_authorized(request: Request) -> bool:
    if not settings.api_token:
        return True
    if verify_session_cookie_value(request.cookies.get(SESSION_COOKIE_NAME)):
        return True
    supplied = extract_bearer_or_header_token(request.headers)
    return verify_api_token(supplied)


def is_csrf_valid(request: Request) -> bool:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return True
    origin = request.headers.get("origin")
    if origin and not is_origin_allowed(origin):
        return False
    # If request uses cookie authentication (and not explicit API token header), require double-submit CSRF token
    has_session_cookie = verify_session_cookie_value(request.cookies.get(SESSION_COOKIE_NAME))
    has_header_token = bool(extract_bearer_or_header_token(request.headers))
    if has_session_cookie and not has_header_token:
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get("x-csrf-token")
        if not csrf_cookie or not csrf_header:
            return False
        return hmac.compare_digest(csrf_cookie, csrf_header)
    return True
