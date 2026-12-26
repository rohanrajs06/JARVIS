# System Architecture

## Backend (`backend/app/`)
- `main.py`: FastAPI app, `SecurityMiddleware`, global exception handler, `/ws` WebSocket endpoint, and `lifespan` (DB init + `task_scheduler_loop`).
- `api/routes.py`: REST APIs for chat, conversations, auth/sessions, approvals, memory, documents, vision, tasks, telemetry, Ollama/provider switching, logs, settings, and export.
- `ai/`: `ModelProvider`, `OpenAICompatibleProvider`, `providers/ollama.py`, `orchestrator.py` (intent, task plan, context summarization), `tools/registry.py`, and `service.py`.
- `security/auth.py`: Session cookies, CSRF double-submit verification, Origin validation, constant-time token checks.
- `services/`: `approval_service.py`, `audit_service.py`, `connection_manager.py`, `conversation_service.py`, `pending_modules.py`.
- `file_intelligence/parser.py`: PDF, DOCX, XLSX, TXT/MD/CSV/JSON/code extraction, filename sanitization, image MIME helpers.
- `web_research/engine.py`: DuckDuckGo search + `http(s)` page excerpt extraction.
- `system/telemetry.py`: Non-blocking `psutil` CPU/RAM/disk/network/battery/process telemetry.
- `tasks/scheduler.py`: Persistent tasks & recurring reminders with background WebSocket alerts.
- `voice/tts.py`: Neural TTS via `edge-tts`.

## Frontend (`frontend/src/`)
- `App.tsx`: Main HUD, startup/unlock flow, live telemetry, `ApprovalModal`, `WorkspaceDrawer`.
- `components/`: `ChatPanel.tsx`, `JarvisCore.tsx`, `StatusChip.tsx`, `WorkspaceDrawer.tsx`, `ApprovalModal.tsx`.
- `hooks/`: `useJarvisSocket.ts` (auto-reconnect WebSocket), `useVoiceRecognition.ts` (wake-word STT + error reporting).
- `services/api.ts`: Cookie + CSRF-aware REST client.

## Desktop (`electron/`)
- `main.cjs`: Spawns `uvicorn`, polls `/api/health`, enforces `sandbox: true`, `contextIsolation: true`, `nodeIntegration: false`, navigation guards, and system tray lifecycle.
- `preload.cjs`: Allowlisted `contextBridge` API (`jarvisDesktop`).
