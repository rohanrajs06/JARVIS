from collections.abc import AsyncIterator
import json

from backend.app.ai.orchestrator import (
    build_task_plan,
    detect_intent,
    summarize_context_if_needed,
)
from backend.app.ai.provider import ModelProvider, OpenAICompatibleProvider
from backend.app.ai.providers.ollama import DEFAULT_OLLAMA_HOST, build_ollama_provider
from backend.app.ai.tools.registry import TOOL_DEFINITIONS, execute_tool
from backend.app.core.config import settings


class AIService:
    def __init__(self) -> None:
        self.provider: ModelProvider | None = None
        self.provider_mode: str = "cloud"
        self.active_model: str = settings.ai_model
        self.active_base_url: str = settings.ai_base_url

        if settings.ai_api_key:
            if "11434" in settings.ai_base_url or settings.ai_api_key.lower() in {"local", "ollama"}:
                self.provider_mode = "ollama"
            self.provider = OpenAICompatibleProvider(
                api_key=settings.ai_api_key,
                base_url=settings.ai_base_url,
                model=settings.ai_model,
                timeout_seconds=settings.ai_timeout_seconds,
            )
        self.system_prompt = settings.ai_system_prompt

    @property
    def is_configured(self) -> bool:
        return self.provider is not None

    def get_provider_info(self) -> dict:
        return {
            "configured": self.is_configured,
            "mode": self.provider_mode,
            "model": self.active_model,
            "base_url": self.active_base_url,
        }

    def switch_provider(
        self,
        mode: str,
        model: str | None = None,
        base_url: str | None = None,
    ) -> dict:
        clean_mode = mode.strip().lower()
        if clean_mode == "ollama":
            target_model = (model or "qwen3:4b").strip()
            target_host = (base_url or DEFAULT_OLLAMA_HOST).strip()
            self.provider = build_ollama_provider(
                model=target_model,
                host=target_host,
                timeout_seconds=settings.ai_timeout_seconds,
            )
            self.provider_mode = "ollama"
            self.active_model = target_model
            self.active_base_url = self.provider.base_url
            return self.get_provider_info()

        if clean_mode == "cloud":
            if not settings.ai_api_key:
                raise RuntimeError("Cloud AI requires JARVIS_AI_API_KEY in .env.")
            target_model = (model or settings.ai_model).strip()
            target_url = (base_url or settings.ai_base_url).strip()
            self.provider = OpenAICompatibleProvider(
                api_key=settings.ai_api_key,
                base_url=target_url,
                model=target_model,
                timeout_seconds=settings.ai_timeout_seconds,
            )
            self.provider_mode = "cloud"
            self.active_model = target_model
            self.active_base_url = target_url
            return self.get_provider_info()

        raise ValueError("Unsupported provider mode. Choose 'cloud' or 'ollama'.")

    async def test_connection(self) -> dict:
        if self.provider is None:
            return {"ok": False, "error": "No AI provider configured."}
        try:
            reply = await self.provider.generate(
                [{"role": "user", "content": "Reply with OK."}]
            )
            return {
                "ok": True,
                "mode": self.provider_mode,
                "model": self.active_model,
                "sample": reply[:80],
            }
        except Exception as exc:
            return {
                "ok": False,
                "mode": self.provider_mode,
                "model": self.active_model,
                "error": str(exc),
            }

    def _prepare_messages(self, messages: list[dict]) -> list[dict]:
        summarized = summarize_context_if_needed(messages, settings.ai_max_context_messages)
        prompt = self.system_prompt.strip()
        if not prompt:
            return summarized
        prepared = [
            message
            for message in summarized
            if not (
                message.get("role") == "system"
                and str(message.get("content", "")).strip() == prompt
            )
        ]
        prepared.insert(0, {"role": "system", "content": prompt})
        return prepared

    async def generate(self, messages: list[dict], use_tools: bool = False) -> str:
        if self.provider is None:
            raise RuntimeError(
                "AI provider is not configured. Set JARVIS_AI_API_KEY and optionally "
                "JARVIS_AI_BASE_URL and JARVIS_AI_MODEL."
            )
        prepared = self._prepare_messages(messages)
        if not use_tools or not hasattr(self.provider, "generate_with_tools"):
            return await self.provider.generate(prepared)

        working = list(prepared)
        for _ in range(4):
            result = await self.provider.generate_with_tools(working, tools=TOOL_DEFINITIONS)
            tool_calls = result.get("tool_calls") or []
            if not tool_calls:
                content = result.get("content") or ""
                if content:
                    return content
                break
            working.append(
                {
                    "role": "assistant",
                    "content": result.get("content") or None,
                    "tool_calls": tool_calls,
                }
            )
            for call in tool_calls:
                fn = call.get("function") or {}
                tool_name = fn.get("name", "")
                tool_result = await execute_tool(tool_name, fn.get("arguments", "{}"))
                working.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", tool_name),
                        "content": json.dumps(tool_result),
                    }
                )
        return await self.provider.generate(working)

    async def stream_with_events(
        self, messages: list[dict], use_tools: bool = True
    ) -> AsyncIterator[dict]:
        """Run intent detection, optional tool calls, and stream final assistant chunks."""
        if self.provider is None:
            raise RuntimeError(
                "AI provider is not configured. Set JARVIS_AI_API_KEY and optionally "
                "JARVIS_AI_BASE_URL and JARVIS_AI_MODEL."
            )
        last_user = next(
            (str(m.get("content", "")) for m in reversed(messages) if m.get("role") == "user"),
            "",
        )
        intent = detect_intent(last_user)
        yield {"type": "plan", "intent": intent, "steps": build_task_plan(intent, last_user)}

        prepared = self._prepare_messages(messages)
        working = list(prepared)
        tools_used = False

        if use_tools and hasattr(self.provider, "generate_with_tools"):
            for _ in range(4):
                try:
                    result = await self.provider.generate_with_tools(
                        working, tools=TOOL_DEFINITIONS
                    )
                except Exception:
                    break
                tool_calls = result.get("tool_calls") or []
                if not tool_calls:
                    content = (result.get("content") or "").strip()
                    if content:
                        yield {"type": "chunk", "content": content}
                        yield {"type": "done", "content": content}
                        return
                    break

                tools_used = True
                working.append(
                    {
                        "role": "assistant",
                        "content": result.get("content") or None,
                        "tool_calls": tool_calls,
                    }
                )
                for call in tool_calls:
                    fn = call.get("function") or {}
                    tool_name = fn.get("name", "")
                    raw_args = fn.get("arguments", "{}")
                    yield {"type": "tool_call", "name": tool_name, "arguments": raw_args}
                    tool_result = await execute_tool(tool_name, raw_args)
                    yield {"type": "tool_result", "name": tool_name, "result": tool_result}
                    working.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id", tool_name),
                            "content": json.dumps(tool_result),
                        }
                    )

        full_text_parts: list[str] = []
        if hasattr(self.provider, "stream_generate"):
            try:
                async for token in self.provider.stream_generate(working):
                    full_text_parts.append(token)
                    yield {"type": "chunk", "content": token}
            except Exception:
                if not full_text_parts:
                    fallback = await self.provider.generate(working)
                    full_text_parts.append(fallback)
                    yield {"type": "chunk", "content": fallback}
        else:
            fallback = await self.provider.generate(working)
            full_text_parts.append(fallback)

        final_text = "".join(full_text_parts).strip()
        if not final_text and tools_used:
            final_text = "Completed the requested tools."
            yield {"type": "chunk", "content": final_text}
        yield {"type": "done", "content": final_text}


ai_service = AIService()
