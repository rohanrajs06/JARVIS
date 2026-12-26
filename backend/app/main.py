from contextlib import asynccontextmanager
from datetime import datetime, timezone
import asyncio
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from backend.app.api.routes import router
from backend.app.core.config import settings, validate_startup_security
from backend.app.core.database import init_database
from backend.app.security.auth import (
    SESSION_COOKIE_NAME,
    extract_bearer_or_header_token,
    is_csrf_valid,
    is_origin_allowed,
    is_request_authorized,
    verify_api_token,
    verify_session_cookie_value,
)
from backend.app.services.audit_service import log_activity
from backend.app.services.connection_manager import ConnectionManager
from backend.app.ai.service import ai_service
from backend.app.services.conversation_service import (
    append_message,
    create_conversation,
    get_context,
    get_conversation,
)
from backend.app.services.pending_modules import list_documents, list_memories
from backend.app.tasks.scheduler import task_scheduler_loop


scheduler_running = False
logger = logging.getLogger("jarvis.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler_running
    validate_startup_security()
    init_database()
    scheduler_running = True
    scheduler_task = asyncio.create_task(task_scheduler_loop(connections.broadcast))
    try:
        yield
    finally:
        scheduler_running = False
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="JARVIS Personal AI Operating System",
    description="Modular backend for the JARVIS personal AI operating system.",
    version="0.1.0",
    lifespan=lifespan,
)


PUBLIC_API_PATHS = {"/api/health", "/api/auth/status", "/api/auth/session"}


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid4())
        if request.url.path.startswith("/api/") and request.method != "OPTIONS":
            if not is_csrf_valid(request):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "CSRF or origin validation failed", "request_id": request_id},
                )
            if settings.api_token and request.url.path not in PUBLIC_API_PATHS:
                if not is_request_authorized(request):
                    return JSONResponse(
                        status_code=401,
                        content={"detail": "Unauthorized", "request_id": request_id},
                    )
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=()"
        return response


app.add_middleware(SecurityMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

connections = ConnectionManager()
app.include_router(router, prefix="/api")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log_activity("error", f"unhandled:{request.url.path}", str(exc), status="error")
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.get("/")
async def root():
    return {
        "name": "JARVIS",
        "status": "online",
        "phase": 2,
        "api": "/docs",
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    if not is_origin_allowed(websocket.headers.get("origin")):
        await websocket.close(code=1008)
        return
    if len(connections.active) >= 20:
        await websocket.close(code=1008)
        return
    if settings.api_token:
        cookie_ok = verify_session_cookie_value(websocket.cookies.get(SESSION_COOKIE_NAME))
        header_token = extract_bearer_or_header_token(websocket.headers)
        if not (cookie_ok or verify_api_token(header_token)):
            await websocket.close(code=1008)
            return
    await connections.connect(websocket)
    await websocket.send_json(
        {
            "type": "connection",
            "status": "connected",
            "message": "JARVIS backend connection established.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    try:
        while True:
            payload = await websocket.receive_json()
            text = str(payload.get("text", "")).strip()
            if not text:
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": "Message text cannot be empty.",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
                continue
            conversation_id = payload.get("conversation_id")
            if conversation_id:
                if get_conversation(str(conversation_id)) is None:
                    await websocket.send_json(
                        {"type": "error", "message": "Conversation not found"}
                    )
                    continue
                conversation_id = str(conversation_id)
            else:
                conversation_id = create_conversation()["id"]

            append_message(conversation_id, "user", text)
            context = get_context(conversation_id, settings.ai_max_context_messages)
            memories = list_memories(text)
            documents = list_documents(text)
            knowledge = []
            for item in memories[:3]:
                knowledge.append(f"Memory '{item['key']}': {item['content']}")
            for item in documents[:3]:
                knowledge.append(f"Document '{item['name']}': {item['content'][:4000]}")
            if knowledge:
                context.insert(0, {
                    "role": "system",
                    "content": "Use only as relevant personal context:\n" + "\n\n".join(knowledge),
                })
            try:
                final_content = ""
                async for event in ai_service.stream_with_events(context, use_tools=True):
                    event_type = event.get("type")
                    if event_type == "tool_call":
                        await websocket.send_json(
                            {
                                "type": "tool_call",
                                "conversation_id": conversation_id,
                                "name": event.get("name"),
                                "arguments": event.get("arguments"),
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            }
                        )
                    elif event_type == "tool_result":
                        result_payload = event.get("result") or {}
                        await websocket.send_json(
                            {
                                "type": "tool_result",
                                "conversation_id": conversation_id,
                                "name": event.get("name"),
                                "result": result_payload,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            }
                        )
                        if (
                            isinstance(result_payload, dict)
                            and result_payload.get("status") == "approval_required"
                            and isinstance(result_payload.get("approval"), dict)
                        ):
                            await websocket.send_json(
                                {
                                    "type": "approval_required",
                                    "conversation_id": conversation_id,
                                    "approval": result_payload["approval"],
                                    "timestamp": datetime.now(timezone.utc).isoformat(),
                                }
                            )
                    elif event_type == "chunk":
                        await websocket.send_json(
                            {
                                "type": "stream_chunk",
                                "conversation_id": conversation_id,
                                "content": event.get("content", ""),
                            }
                        )
                    elif event_type == "done":
                        final_content = str(event.get("content", ""))

                append_message(conversation_id, "assistant", final_content)
                await websocket.send_json(
                    {
                        "type": "message",
                        "role": "assistant",
                        "conversation_id": conversation_id,
                        "content": final_content,
                        "received": text,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
            except Exception as exc:
                await websocket.send_json(
                    {
                        "type": "error",
                        "conversation_id": conversation_id,
                        "message": str(exc),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )
    except WebSocketDisconnect:
        connections.disconnect(websocket)

