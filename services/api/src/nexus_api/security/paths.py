from __future__ import annotations

import re
from pathlib import Path

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


class SecurityViolationError(PermissionError):
    """Raised when an operation violates path confinement or security policy."""


def is_within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def resolve_confined_path(raw_path: str | Path, approved_roots: list[Path]) -> Path:
    """Resolve a path and verify it lies strictly inside one of approved_roots."""
    if not approved_roots:
        raise SecurityViolationError(
            "No approved root directories are configured. Add an approved root in Settings first."
        )

    raw_str = str(raw_path)
    if "\x00" in raw_str:
        raise SecurityViolationError("Path contains null byte.")

    candidate = Path(raw_str).expanduser()
    resolved = candidate.resolve(strict=False)

    for root in approved_roots:
        if is_within_root(resolved, root):
            return resolved

    raise SecurityViolationError(
        f"Path '{resolved}' is outside approved roots."
    )


def sanitize_filename(name: str, replacement: str = "_") -> str:
    """Normalize a filename safely for Windows and POSIX filesystems."""
    cleaned = _INVALID_FILENAME_CHARS.sub(replacement, name).strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return "unnamed_file"
    stem = Path(cleaned).stem.upper()
    if stem in _RESERVED_WINDOWS_NAMES:
        cleaned = f"_{cleaned}"
    return cleaned
