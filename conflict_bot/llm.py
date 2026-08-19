from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def complete(self, system: str, user: str) -> str:
        if not self.settings.llm_api_key:
            raise LLMUnavailable("LLM_API_KEY is not configured")
        payload = {
            "model": self.settings.llm_model,
            "temperature": 0.2,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        headers = {"Authorization": f"Bearer {self.settings.llm_api_key}"}
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
                    response = await client.post(
                        f"{self.settings.llm_base_url}/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    response.raise_for_status()
                    data: dict[str, Any] = response.json()
                    return str(data["choices"][0]["message"]["content"])
            except (httpx.HTTPError, KeyError, IndexError, TypeError) as error:
                if attempt == 1:
                    logger.warning("LLM request failed: %s", type(error).__name__)
                    raise LLMUnavailable from error
                await asyncio.sleep(0.5)
        raise LLMUnavailable

    async def complete_json(self, system: str, user: str) -> dict[str, Any]:
        text = await self.complete(system, user)
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise LLMUnavailable("LLM returned a non-object")
        return parsed
