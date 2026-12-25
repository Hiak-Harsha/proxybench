from __future__ import annotations

from typing import Any

from nexus_api.intelligence.providers.ollama import OllamaProvider
from nexus_api.intelligence.providers.openai_compat import OpenAICompatProvider
from nexus_api.persistence.db import Database
from nexus_api.persistence.models import AIUsageRecord
from nexus_api.security.credentials import CredentialVault


class ModelGateway:
    """Privacy-aware, provider-neutral AI routing gateway.

    Enforces local-only mode by default. Never falls back to a cloud provider unless
    explicitly enabled in user settings AND a credential reference exists in the vault.
    """

    def __init__(
        self,
        *,
        db: Database,
        ollama: OllamaProvider,
        vault: CredentialVault,
    ) -> None:
        self.db = db
        self.ollama = ollama
        self.vault = vault

    def _record_usage(
        self,
        *,
        provider: str,
        model: str,
        purpose: str,
        succeeded: bool,
        local_only: bool,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
    ) -> None:
        with self.db.session() as session:
            session.add(
                AIUsageRecord(
                    provider=provider,
                    model=model,
                    purpose=purpose,
                    succeeded=succeeded,
                    local_only=local_only,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                )
            )

    def generate_json(
        self,
        prompt: str,
        *,
        purpose: str = "planning",
        allow_cloud_ai: bool = False,
        ollama_model: str | None = None,
        cloud_model: str = "gpt-4o-mini",
        cloud_base_url: str = "https://api.openai.com/v1",
    ) -> tuple[str | None, str]:
        """Try local Ollama first, optionally falling back to cloud only if permitted."""
        local_model = ollama_model or self.ollama.default_model
        local_out = self.ollama.generate_json(prompt, model=local_model)
        if local_out:
            self._record_usage(
                provider="ollama",
                model=local_model,
                purpose=purpose,
                succeeded=True,
                local_only=True,
            )
            return local_out, "ollama"

        self._record_usage(
            provider="ollama",
            model=local_model,
            purpose=purpose,
            succeeded=False,
            local_only=True,
        )

        if not allow_cloud_ai:
            return None, "deterministic_fallback"

        api_key = self.vault.get_secret("cloud_openai_api_key")
        if not api_key:
            return None, "deterministic_fallback"

        cloud = OpenAICompatProvider(base_url=cloud_base_url, model=cloud_model, api_key=api_key)
        cloud_out, tokens = cloud.generate_json(prompt)
        self._record_usage(
            provider="openai_compat",
            model=cloud_model,
            purpose=purpose,
            succeeded=bool(cloud_out),
            local_only=False,
            prompt_tokens=tokens.get("prompt_tokens", 0),
            completion_tokens=tokens.get("completion_tokens", 0),
        )
        if cloud_out:
            return cloud_out, "openai_compat"
        return None, "deterministic_fallback"

    async def provider_status(self, *, allow_cloud_ai: bool, ollama_model: str) -> dict[str, Any]:
        ollama_info = await self.ollama.check_health(timeout=2.0)
        has_cloud_key = self.vault.get_secret("cloud_openai_api_key") is not None
        return {
            "providers": [
                {
                    **ollama_info,
                    "configured_model": ollama_model,
                    "local_only": not allow_cloud_ai,
                },
                {
                    "provider": "openai_compat",
                    "available": bool(allow_cloud_ai and has_cloud_key),
                    "enabled": allow_cloud_ai,
                    "credential_configured": has_cloud_key,
                    "vault_backend": self.vault.backend,
                },
            ]
        }
