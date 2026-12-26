# JARVIS Personal AI Operating System

JARVIS is a modular personal AI operating system built with FastAPI, SQLAlchemy, and React + TypeScript + Tailwind CSS.

## Implementation status

Implemented (Phases 1–6):
- Complete modular backend (`ai`, `automation`, `file_intelligence`, `memory`, `system`, `tasks`, `voice`) and React/Vite/Tailwind frontend
- FastAPI health, status, and runtime settings endpoints (`/api/health`, `/api/status`, `/api/settings/summary`)
- WebSocket `/ws` with real-time token streaming (`stream_chunk`), tool execution events (`tool_call`, `tool_result`), and proactive task alerts (`task_alert`)
- OpenAI-compatible AI provider interface supporting cloud APIs or local LLMs (e.g., Ollama) + agentic tool-calling registry
- Multimodal image/vision analysis endpoint (`POST /api/vision/analyze`)
- Browser speech recognition with configurable wake phrase, microphone error handling, neural TTS (`POST /api/voice/speak` via `edge-tts`), and Stop-Speaking controls
- SQLite conversation, memory, document, task, and audit log persistence (with PostgreSQL-ready `JARVIS_DATABASE_URL`)
- Hybrid TF-IDF + exact-match memory/document retrieval, memory editing, expiration (`expires_at`), and automatic secret/API-key filtering
- Document upload & parsing (`POST /api/documents/upload`) for `.pdf`, `.docx`, `.txt`, `.md`, `.csv`, `.json`, and code files
- Live system telemetry (`GET /api/system/telemetry` via `psutil`) for CPU, RAM, disk, network, battery, and top processes
- Task & reminder scheduler (`GET/POST/PATCH/DELETE /api/tasks`) with background WebSocket alerts
- Opt-in allowlisted Windows desktop automation (`open_app`, `open_url`, `open_folder`, `media_control`, clipboard, `search_files`) with UI confirmation prompt and audit logging
- Activity logs (`GET /api/logs`), full JSON data export (`GET /api/export`), and Workspace Command Center drawer
- Electron desktop wrapper (`electron/main.cjs`, `scripts/start-desktop.ps1`)

## Prerequisites

- Python 3.12 or newer
- Node.js 20 or newer
- npm 10 or newer

## Run backend

```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

API documentation: http://127.0.0.1:8000/docs

## Run frontend

In a second terminal:

```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS\frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173

## Run desktop app (optional)

```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
npm install --save-dev electron
.\scripts\start-desktop.ps1
```

## Environment

Copy `.env.example` to `.env`. Never place API keys in frontend files or commit `.env`.

- `JARVIS_AI_API_KEY`: API key for your OpenAI-compatible provider (or `local` for Ollama).
- `JARVIS_AI_BASE_URL`: Provider base URL (e.g., `http://127.0.0.1:11434/v1`).
- `JARVIS_AI_MODEL`: Model name (e.g., `gpt-4o-mini` or `qwen3:4b`).
- `JARVIS_AUTOMATION_ENABLED`: Set `true` to enable allowlisted desktop automation.
- `JARVIS_API_TOKEN`: Optional bearer/header token for securing `/api/*` and `/ws`.
