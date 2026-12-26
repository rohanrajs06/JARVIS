# Testing Guide

## Backend Tests (`pytest`)
Run all 32 backend tests (API, security, Phase A approvals, Phase B–E orchestrator/Ollama/memory, and master hardening):
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
.\.venv\Scripts\python.exe -m pytest -v
```

## Frontend Tests & Build (`vitest`, `tsc`, `vite`)
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS\frontend
npm test
npm run build
```

## Test Coverage Summary
- **Authentication & Sessions:** Unauthorized rejection, cookie session unlock, logout, fail-closed production mode.
- **CSRF & WebSocket Security:** CSRF double-submit enforcement, Origin validation, query-string token rejection.
- **Approval Security:** AI tool-call pending approval creation, expiration, single-use, argument tampering rejection, concurrent approval race protection.
- **Features:** Chat, conversation history, memory secret guard & duplicate detection, PDF/MD/XLSX upload & filename sanitization, recurring tasks, telemetry, Ollama status & provider switching.
- **SSRF & Web Research:** Localhost, private IPv4/IPv6, cloud metadata IP, unsafe schemes (`file://`, `ftp://`), and malicious HTTP 302 redirects to internal addresses.
- **Health Readiness:** `/api/health/ready` real database, parser, approval, and Ollama checks.
- **Session Renewal:** `/api/auth/renew` and empty token credential rejection.
