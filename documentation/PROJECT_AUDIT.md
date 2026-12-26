# JARVIS Project Audit

**Audit Date:** 2026-12-25  
**Scope:** Full inspection of `backend/`, `frontend/`, `electron/`, `scripts/`, `.env.example`, and tests.

---

## 1. Existing Architecture

- **Backend (`backend/app/`):** FastAPI application (`main.py`, `api/routes.py`) with SQLAlchemy + SQLite (`core/database.py`), Pydantic settings (`core/config.py`), OpenAI-compatible AI provider (`ai/provider.py`, `ai/service.py`), tool registry (`ai/tools/registry.py`), services (`conversation_service.py`, `pending_modules.py`, `audit_service.py`), system telemetry (`system/telemetry.py`), desktop automation (`automation/desktop.py`), file parsing (`file_intelligence/parser.py`), hybrid memory ranking (`memory/store.py`), neural TTS (`voice/tts.py`), and task scheduler (`tasks/scheduler.py`).
- **Frontend (`frontend/src/`):** React 19 + TypeScript + Vite + Tailwind CSS + Framer Motion + Lucide icons (`App.tsx`, `ChatPanel.tsx`, `JarvisCore.tsx`, `StatusChip.tsx`, `WorkspaceDrawer.tsx`, `useJarvisSocket.ts`, `useVoiceRecognition.ts`, `services/api.ts`).
- **Desktop (`electron/main.cjs`, `scripts/start-desktop.ps1`):** Electron wrapper spawning `uvicorn` and loading the frontend.

---

## 2. Working Features

- FastAPI `/api/health`, `/api/status`, `/api/system/telemetry`, `/api/logs`, `/api/settings/summary`, `/api/export`.
- SQLite conversation CRUD (`/api/conversations`) and message context retrieval.
- OpenAI-compatible chat (`POST /api/chat`) and WebSocket (`/ws`) with streaming and tool-calling loop.
- Hybrid TF-IDF + exact-match memory/document search, memory CRUD + secret pattern guard + expiration.
- PDF, DOCX, TXT, MD, CSV, JSON, and code file upload & text extraction (`/api/documents/upload`).
- Task CRUD (`/api/tasks`) and neural TTS (`/api/voice/speak`).
- Live CPU, RAM, disk, network, and battery telemetry via `psutil`.
- 17 passing backend `pytest` tests and clean `tsc -b && vite build`.

---

## 3. Partially Working Features

- **Task Scheduler WebSocket Broadcast (`connection_manager.py` vs `main.py`):** `main.py` passes `connections.broadcast` to `task_scheduler_loop`, but `ConnectionManager` in `backend/app/services/connection_manager.py` does not implement `broadcast()` yet.
- **WebSocket Reconnection (`useJarvisSocket.ts`):** Opens a WebSocket once on mount without exponential backoff reconnection if the backend restarts.
- **Web Research (`pending_modules.py`):** Queries DuckDuckGo Instant Answer API snippets only; does not fetch/summarize full linked pages.
- **Local AI (Ollama):** Works only via manual `.env` edits; no runtime Ollama detection, model listing, or UI provider switcher.
- **Frontend Tests (`frontend/package.json`):** `vitest` is configured in scripts, but no frontend `.test.ts(x)` files exist yet.

---

## 4. Missing Features

- **Backend-Enforced Action Approval Workflow:** AI tool calls (`run_desktop_action`) currently execute directly when `JARVIS_AUTOMATION_ENABLED=true` instead of creating a single-use, expiring, argument-hashed pending approval for user confirmation.
- **Safe Session Authentication (without `VITE_` token exposure):** Frontend currently reads `VITE_JARVIS_API_TOKEN`, which embeds the secret into the client bundle.
- **Ollama Service Integration:** Auto-detection, `/api/tags` model listing, and live cloud/local provider switching.
- **Electron Hardening:** Strict IPC preload bridge, clean backend health-check/shutdown lifecycle, and Windows packaging config.

---

## 5. Security Vulnerabilities

1. **CRITICAL — API Token Exposure in Frontend Bundle:** `frontend/src/services/api.ts` and `frontend/src/hooks/useJarvisSocket.ts` read `VITE_JARVIS_API_TOKEN`, exposing any configured API token in static JS assets and WebSocket query strings (`?token=...`), which can leak into logs/browser history.
2. **CRITICAL — Unapproved AI Computer-Control Execution:** `backend/app/ai/tools/registry.py` directly calls `run_desktop_action()` during an AI tool-call loop without requiring per-action user approval, expiration, or argument integrity verification.
3. **HIGH — Unauthenticated WebSocket & Sensitive Routes When Token Is Unset / Weakly Bound:** `SecurityMiddleware` skips auth if `JARVIS_API_TOKEN` is unset, and `main.py` checks `request.url.path.startswith("/api/")` but WebSocket auth relies on query-string `?token=`.
4. **MEDIUM — Secret Leakage Risk in Logs:** `audit_service.py` truncates `detail` but does not scrub bearer tokens or API key patterns before persisting.
5. **MEDIUM — Duplicate `settings` Import (`main.py` line 15)** and broad `except Exception: pass` in `task_scheduler_loop`.

---

## 6. Performance Problems

- `list_memories` and `list_documents` load up to 250 rows into Python memory for TF-IDF ranking on every chat message.
- `psutil.cpu_percent(interval=0.1)` blocks the async event loop briefly on each `/api/system/telemetry` request (should run in threadpool or use non-blocking `interval=None`).
- `useJarvisSocket.ts` does not reconnect automatically on socket drop.

---

## 7. Technical Debt

- Empty `.gitkeep` placeholder files remain across `backend/app/schemas/`, `backend/app/security/`, `backend/app/web_research/`, `frontend/src/screens/`, etc.
- `pending_modules.py` still houses mixed responsibilities (memories, documents, web research) that should be cleanly separated.
- Duplicate `from backend.app.core.config import settings` in `backend/app/main.py`.
- No frontend unit tests (`vitest`) yet.

---

## 8. Recommended Implementation Order

- **Phase A (Current):** Fix `VITE_JARVIS_API_TOKEN` exposure with safe session cookie/header auth, harden CORS/localhost & log scrubbing, fix `ConnectionManager.broadcast`, implement backend-enforced single-use expiring action approvals (`PendingApproval` + `/api/approvals/*`), add frontend Approval Dialog + Auth Unlock UI, and add comprehensive security tests.
- **Phase B:** Upgrade AI orchestrator, intent/task planning, context summarization, and full Ollama local integration (detection, model list, live provider switching).
- **Phase C:** Upgrade voice engine, memory categories/summarization/duplicate detection, document summarization, and multi-source web page research.
- **Phase D:** Upgrade automation, non-blocking telemetry + last-updated UI, task manager, and unified HUD screens.
- **Phase E:** Harden Electron (`preload.cjs`, IPC allowlist, lifecycle), Windows packaging, and full integration tests.
