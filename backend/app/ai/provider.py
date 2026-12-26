from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
import json

import httpx


class ModelProvider(ABC):
    @abstractmethod
    async def generate(self, messages: list[dict]) -> str:
        raise NotImplementedError

    async def generate_with_tools(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> dict:
        content = await self.generate(messages)
        return {"content": content, "tool_calls": []}

    async def stream_generate(self, messages: list[dict]) -> AsyncIterator[str]:
        content = await self.generate(messages)
        if content:
            yield content


class OpenAICompatibleProvider(ModelProvider):
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: float,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def generate(self, messages: list[dict]) -> str:
        result = await self.generate_with_tools(messages, tools=None)
        content = result.get("content") or ""
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("The AI provider returned an empty response.")
        return content.strip()

    async def generate_with_tools(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> dict:
        payload: dict = {"model": self.model, "messages": messages}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            response.raise_for_status()
            data = response.json()

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise RuntimeError("The AI provider returned no choices.")

        message = choices[0].get("message", {})
        content = message.get("content") or ""
        tool_calls = message.get("tool_calls") or []
        return {
            "content": content.strip() if isinstance(content, str) else "",
            "tool_calls": tool_calls if isinstance(tool_calls, list) else [],
            "raw_message": message,
        }

    async def stream_generate(self, messages: list[dict]) -> AsyncIterator[str]:
        payload = {"model": self.model, "messages": messages, "stream": True}
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    text = delta.get("content")
                    if isinstance(text, str) and text:
                        yield text
