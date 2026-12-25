from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_params_hash(capability_id: str, params: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash binding approval to exact action & params."""
    canonical = json.dumps(
        {"capability_id": capability_id, "params": params},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
