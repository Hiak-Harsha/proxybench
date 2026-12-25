from __future__ import annotations

from typing import Any

import httpx
from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.integrations.base import ConnectorStatus, ExternalConnector
from nexus_api.security.credentials import CredentialVault


class GitHubConnector(ExternalConnector):
    id = "github"
    name = "GitHub REST Integration"
    category = "developer_tools"

    def __init__(self, vault: CredentialVault) -> None:
        self.vault = vault

    def status(self) -> ConnectorStatus:
        has_token = self.vault.get_secret("github_token") is not None
        return ConnectorStatus(
            id=self.id,
            name=self.name,
            category=self.category,
            connected=True,
            requires_auth=False,
            capabilities=["github.repo_info"],
            details={"token_configured": has_token, "vault_backend": self.vault.backend},
        )


class GitHubRepoInfoCapability(Capability):
    spec = CapabilitySpec(
        id="github.repo_info",
        name="GitHub Repository Info",
        description="Fetch structured metadata for a public (or token-authorized) GitHub repository via REST API.",
        risk_level=RiskLevel.L0,
        timeout_seconds=20,
        requires_root_path=False,
        category="integrations",
        input_schema={
            "type": "object",
            "properties": {"repo": {"type": "string", "description": "owner/name"}},
            "required": ["repo"],
        },
    )

    def __init__(self, vault: CredentialVault | None = None) -> None:
        self.vault = vault

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        return {"action": "github_get_repo", "repo": str(params.get("repo", ""))}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        repo = str(params["repo"]).strip().strip("/")
        if "/" not in repo or len(repo.split("/")) != 2:
            raise ValueError(f"Expected 'owner/repo' format, got '{repo}'.")

        headers = {"Accept": "application/vnd.github+json", "User-Agent": "ProxyBench/0.1"}
        if self.vault:
            token = self.vault.get_secret("github_token")
            if token:
                headers["Authorization"] = f"Bearer {token}"

        with httpx.Client(timeout=15.0) as client:
            resp = client.get(f"https://api.github.com/repos/{repo}", headers=headers)
            resp.raise_for_status()
            data = resp.json()

        return CapabilityResult(
            output={
                "full_name": data.get("full_name"),
                "description": data.get("description"),
                "language": data.get("language"),
                "stars": data.get("stargazers_count"),
                "forks": data.get("forks_count"),
                "open_issues": data.get("open_issues_count"),
                "default_branch": data.get("default_branch"),
                "html_url": data.get("html_url"),
            },
            summary=f"GitHub {data.get('full_name')}: {data.get('stargazers_count')} stars, lang={data.get('language')}.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        return VerificationCheck(
            verifier="github.repo_metadata_present",
            passed=bool(result.output.get("full_name") and result.output.get("html_url")),
            evidence={"full_name": result.output.get("full_name"), "stars": result.output.get("stars")},
        )
