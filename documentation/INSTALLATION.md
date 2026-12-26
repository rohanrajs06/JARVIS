# Installation Guide

## Prerequisites
- Windows 11 (or Windows 10+)
- Python 3.12+
- Node.js 20+ & npm 10+
- Optional: [Ollama](https://ollama.com) for local AI (`ollama pull qwen3:4b`)

## 1. Backend Setup
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

## 2. Frontend Setup
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS\frontend
npm install
```

## 3. Environment Setup
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
Copy-Item .env.example .env
```
Edit `.env` to set `JARVIS_AI_API_KEY`, `JARVIS_API_TOKEN`, and `JARVIS_AUTOMATION_ENABLED` as needed.

## 4. Electron Desktop Wrapper (Optional)
```powershell
cd C:\Users\rohan\OneDrive\Desktop\JARVIS
npm install --save-dev electron
```
