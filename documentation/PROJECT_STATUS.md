# Project Status

**Last Updated:** 2026-12-25

## Implemented & Verified
- FastAPI backend with `SecurityMiddleware` (cookie auth, CSRF, Origin checks, security headers, global error handler).
- Mandatory backend-enforced, single-use, expiring, argument-hashed, atomic action approvals + `ApprovalModal` UI.
- AI Orchestrator (intent detection, task planning, context summarization, tool-calling loop, WebSocket streaming).
- Cloud OpenAI-compatible + local Ollama (`qwen3:4b`) detection, model listing, and live switching.
- Hybrid TF-IDF + exact-match memory with categories, expiration, duplicate detection, and secret filtering.
- Document upload & extraction (`.pdf`, `.docx`, `.xlsx`, `.txt`, `.md`, `.csv`, `.json`, code files) with path-traversal sanitization and `<untrusted_document>` isolation.
- Multimodal image analysis (`POST /api/vision/analyze`).
- DuckDuckGo + web page excerpt research (`web_research`).
- Persistent tasks & recurring reminders with background WebSocket alerts.
- Non-blocking `psutil` system telemetry + live HUD dashboard.
- Electron hardened `main.cjs` + `preload.cjs` IPC allowlist.

## Partial / Environment-Dependent
- **Offline Wake-Word / Whisper STT:** Voice currently uses browser `SpeechRecognition` + `edge-tts`; local Whisper/openwakeword is not bundled.
- **Electron Windows Installer:** `electron` package is not installed in `node_modules` yet; run `npm install --save-dev electron` before packaging or running `scripts/start-desktop.ps1`.
- **Live Ollama / Cloud Calls:** Requires local `ollama serve` or valid `JARVIS_AI_API_KEY`.
