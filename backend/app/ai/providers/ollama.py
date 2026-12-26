import httpx

from backend.app.ai.provider import OpenAICompatibleProvider

DEFAULT_OLLAMA_HOST = "http://127.0.0.1:11434"


async def check_ollama_status(
    host: str = DEFAULT_OLLAMA_HOST,
    timeout_seconds: float = 3.0,
) -> dict:
    """Detect whether Ollama is running locally and list installed models."""
    clean_host = host.rstrip("/")
    if clean_host.endswith("/v1"):
        clean_host = clean_host[:-3]
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.get(f"{clean_host}/api/tags")
            response.raise_for_status()
            data = response.json()
        models = [
            item.get("name")
            for item in data.get("models", [])
            if isinstance(item, dict) and item.get("name")
        ]
        return {
            "running": True,
            "host": clean_host,
            "openai_base_url": f"{clean_host}/v1",
            "models": models,
            "error": None,
        }
    except httpx.TimeoutException:
        return {
            "running": False,
            "host": clean_host,
            "openai_base_url": f"{clean_host}/v1",
            "models": [],
            "error": "Ollama connection timed out.",
        }
    except Exception as exc:
        return {
            "running": False,
            "host": clean_host,
            "openai_base_url": f"{clean_host}/v1",
            "models": [],
            "error": f"Ollama unavailable: {exc}",
        }


def build_ollama_provider(
    model: str = "qwen3:4b",
    host: str = DEFAULT_OLLAMA_HOST,
    timeout_seconds: float = 60.0,
) -> OpenAICompatibleProvider:
    clean_host = host.rstrip("/")
    base_url = clean_host if clean_host.endswith("/v1") else f"{clean_host}/v1"
    return OpenAICompatibleProvider(
        api_key="ollama",
        base_url=base_url,
        model=model,
        timeout_seconds=timeout_seconds,
    )
