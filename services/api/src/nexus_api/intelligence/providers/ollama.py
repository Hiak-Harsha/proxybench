from __future__ import annotations

from typing import Any

import httpx


class OllamaProvider:
    """Local-first Ollama provider adapter."""

    def __init__(self, base_url: str = "http://127.0.0.1:11434", default_model: str = "llama3.2:latest") -> None:
        self.base_url = base_url.rstrip("/")
        self.default_model = default_model

    async def check_health(self, timeout: float = 2.0) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
                models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
                return {
                    "provider": "ollama",
                    "available": True,
                    "base_url": self.base_url,
                    "models": models,
                    "default_model": self.default_model,
                }
        except Exception as exc:
            return {
                "provider": "ollama",
                "available": False,
                "base_url": self.base_url,
                "models": [],
                "default_model": self.default_model,
                "error": str(exc),
            }

    def generate_json(self, prompt: str, model: str | None = None, timeout: float = 12.0) -> str | None:
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1},
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(f"{self.base_url}/api/generate", json=payload)
                resp.raise_for_status()
                return str(resp.json().get("response", "")).strip() or None
        except Exception:
            return None
