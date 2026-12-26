# Troubleshooting

## Backend returns 503 "AI provider is not configured"
- Ensure `.env` has `JARVIS_AI_API_KEY` set (for Ollama, set `JARVIS_AI_API_KEY=ollama`, `JARVIS_AI_BASE_URL=http://127.0.0.1:11434/v1`, `JARVIS_AI_MODEL=qwen3:4b`), or switch to Ollama in **Workspace -> Settings**.

## Ollama shows "Unavailable"
- Verify Ollama is running (`ollama serve`) and listening on `http://127.0.0.1:11434`.
- Confirm `qwen3:4b` is pulled (`ollama list`).

## Voice Recognition ("Microphone access denied")
- Browser SpeechRecognition requires Chrome or Microsoft Edge on `localhost` / `127.0.0.1` with microphone permission granted.

## Automation returns 403 "Desktop automation is disabled"
- Set `JARVIS_AUTOMATION_ENABLED=true` in `.env` and restart the backend. Every action still requires explicit user approval.

## Production startup fails with `JARVIS_API_TOKEN` error
- When `JARVIS_ENVIRONMENT=production`, `JARVIS_API_TOKEN` must be at least 16 characters.
