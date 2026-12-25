from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class ConnectorStatus(BaseModel):
    id: str
    name: str
    category: str
    connected: bool
    requires_auth: bool
    capabilities: list[str]
    details: dict[str, Any] = {}


class ExternalConnector(ABC):
    """Standardized extension contract for external SaaS / API integrations."""

    id: str
    name: str
    category: str

    @abstractmethod
    def status(self) -> ConnectorStatus:
        """Return connector health & configuration status without leaking secrets."""
