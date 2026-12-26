# Configuration Reference

All backend settings are loaded from `.env` with prefix `JARVIS_` (`backend/app/core/config.py`).

| Variable | Default | Description |
|---|---|---|
| `JARVIS_ENVIRONMENT` | `development` | `development` or `production`. Production fails closed if `JARVIS_API_TOKEN` is missing or <16 chars. |
| `JARVIS_HOST` | `127.0.0.1` | Bind host (`127.0.0.1` recommended for local desktop). |
| `JARVIS_PORT` | `8000` | Backend HTTP/WebSocket port. |
| `JARVIS_DATABASE_URL` | `sqlite:///./backend/data/jarvis.db` | SQLAlchemy DB URL (supports PostgreSQL). |
| `JARVIS_CORS_ORIGINS` | `http://127.0.0.1:5173,http://localhost:5173` | Allowed browser origins (wildcard `*` rejected). |
| `JARVIS_API_TOKEN` | *(empty)* | Secret token for API/WebSocket auth. Generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. |
| `JARVIS_COOKIE_SECURE` | `false` | Set `true` when serving over HTTPS. |
| `JARVIS_AI_API_KEY` | *(empty)* | OpenAI-compatible API key (or `ollama` for local Ollama). |
| `JARVIS_AI_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible endpoint (`http://127.0.0.1:11434/v1` for Ollama). |
| `JARVIS_AI_MODEL` | `gpt-4o-mini` | Model ID (e.g., `qwen3:4b` for local Ollama). |
| `JARVIS_AUTOMATION_ENABLED` | `false` | Must be `true` to allow pending approval creation for desktop actions. |
| `JARVIS_WAKE_WORD` | `Hey JARVIS` | Default wake phrase. |
| `JARVIS_RESEARCH_TIMEOUT_SECONDS` | `12` | Timeout for web research HTTP requests. |
