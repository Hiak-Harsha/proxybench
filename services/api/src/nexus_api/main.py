from __future__ import annotations

import hmac
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from nexus_api.api.v1.router import router as v1_router
from nexus_api.automation.browser.capabilities import (
    BrowserDownloadFilesCapability,
    BrowserFillFormDraftCapability,
    BrowserInspectPageCapability,
)
from nexus_api.automation.desktop.capabilities import (
    DesktopConfirmSaveDialogCapability,
    DesktopInspectWindowCapability,
    DesktopInvokeControlCapability,
    DesktopListWindowsCapability,
)
from nexus_api.automation.files.capabilities import (
    BulkRenameCapability,
    ClassifyPlanCapability,
    DiscoverFilesCapability,
    FindDuplicatesCapability,
    OrganizeMoveCapability,
)
from nexus_api.automation.universal.capabilities import (
    BrowserRunStepsCapability,
    HttpRequestCapability,
    ReadTextFileCapability,
    RunCommandCapability,
    WriteTextFileCapability,
)
from nexus_api.capabilities.base import CapabilityRegistry
from nexus_api.core.config import Settings, get_settings
from nexus_api.core.logging import configure_logging, get_logger
from nexus_api.documents.capabilities import (
    ExtractDocumentSummaryCapability,
    ExtractTablesCapability,
)
from nexus_api.execution.coordinator import ExecutionCoordinator
from nexus_api.integrations.github import GitHubConnector, GitHubRepoInfoCapability
from nexus_api.intelligence.gateway import ModelGateway
from nexus_api.intelligence.providers.ollama import OllamaProvider
from nexus_api.orchestration.agent_loop import AutonomousAgentLoop
from nexus_api.persistence.db import Database
from nexus_api.planning.planner import TaskPlanner
from nexus_api.policies.engine import PolicyEngine
from nexus_api.scheduling.service import SchedulerService
from nexus_api.security.credentials import CredentialVault

logger = get_logger("main")


def build_registry(vault: CredentialVault | None = None) -> CapabilityRegistry:
    registry = CapabilityRegistry()
    # Files
    registry.register(DiscoverFilesCapability())
    registry.register(ClassifyPlanCapability())
    registry.register(OrganizeMoveCapability())
    registry.register(FindDuplicatesCapability())
    registry.register(BulkRenameCapability())
    # Documents (Phase 4)
    registry.register(ExtractDocumentSummaryCapability())
    registry.register(ExtractTablesCapability())
    # Browser (Phase 5)
    registry.register(BrowserInspectPageCapability())
    registry.register(BrowserDownloadFilesCapability())
    registry.register(BrowserFillFormDraftCapability())
    # Desktop Windows UIA / Win32 (Phase 9)
    registry.register(DesktopListWindowsCapability())
    registry.register(DesktopInspectWindowCapability())
    registry.register(DesktopInvokeControlCapability())
    registry.register(DesktopConfirmSaveDialogCapability())
    # Universal Primitives
    registry.register(ReadTextFileCapability())
    registry.register(WriteTextFileCapability())
    registry.register(HttpRequestCapability())
    registry.register(RunCommandCapability())
    registry.register(BrowserRunStepsCapability())
    # External Connectors (Phase 10+)
    registry.register(GitHubRepoInfoCapability(vault=vault))
    return registry


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    db = Database(cfg.database_url)
    db.init_schema()

    vault = CredentialVault(cfg.data_dir / "credentials.vault.json")
    registry = build_registry(vault=vault)
    connectors = [GitHubConnector(vault=vault)]
    ollama = OllamaProvider(base_url=cfg.ollama_base_url, default_model=cfg.ollama_model)
    gateway = ModelGateway(db=db, ollama=ollama, vault=vault)
    planner = TaskPlanner(registry=registry, ollama=ollama)
    policy = PolicyEngine()
    coordinator = ExecutionCoordinator(
        db=db,
        registry=registry,
        planner=planner,
        policy=policy,
        artifacts_dir=cfg.artifacts_dir,
    )
    agent_loop = AutonomousAgentLoop(
        db=db,
        registry=registry,
        gateway=gateway,
        policy=policy,
        artifacts_dir=cfg.artifacts_dir,
    )
    scheduler = SchedulerService(db=db, coordinator=coordinator, default_roots=cfg.approved_roots)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        recovered = coordinator.recover_interrupted_tasks()
        scheduler.start()
        logger.info("NEXUS API started on %s:%s (recovered=%d)", cfg.api_host, cfg.api_port, len(recovered))
        yield
        scheduler.shutdown()
        logger.info("NEXUS API shutting down.")

    app = FastAPI(
        title="NEXUS Local Automation API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.db = db
    app.state.registry = registry
    app.state.connectors = connectors
    app.state.vault = vault
    app.state.ollama = ollama
    app.state.gateway = gateway
    app.state.planner = planner
    app.state.policy = policy
    app.state.coordinator = coordinator
    app.state.agent_loop = agent_loop
    app.state.scheduler = scheduler

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def auth_middleware(request: Request, call_next):
        if cfg.auth_token and request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/health":
            header = request.headers.get("Authorization", "")
            expected = f"Bearer {cfg.auth_token}"
            if not hmac.compare_digest(header, expected):
                return JSONResponse(status_code=401, content={"detail": "Invalid or missing bearer token."})
        return await call_next(request)

    app.include_router(v1_router)
    return app


app = create_app()
