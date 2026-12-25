from __future__ import annotations

import base64
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_protect(data: bytes) -> bytes:
    """Encrypt bytes using Windows DPAPI (CurrentUser scope)."""
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

    in_buf = ctypes.create_string_buffer(data, len(data))
    in_blob = _DataBlob(len(data), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DataBlob()

    ok = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "NEXUS Credential",
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptProtectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(data: bytes) -> bytes:
    """Decrypt bytes protected with Windows DPAPI (CurrentUser scope)."""
    crypt32 = ctypes.windll.crypt32  # type: ignore[attr-defined]
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]

    in_buf = ctypes.create_string_buffer(data, len(data))
    in_blob = _DataBlob(len(data), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_char)))
    out_blob = _DataBlob()

    ok = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise OSError("Windows DPAPI CryptUnprotectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


class CredentialVault:
    """DPAPI-backed local credential vault. Raw secrets never enter SQLite task rows or logs."""

    def __init__(self, vault_path: Path) -> None:
        self.vault_path = vault_path
        self.backend = "windows_dpapi" if os.name == "nt" else "base64_dev_fallback"

    def _load_raw(self) -> dict[str, str]:
        if not self.vault_path.exists():
            return {}
        try:
            return dict(json.loads(self.vault_path.read_text(encoding="utf-8")))
        except Exception:
            return {}

    def _save_raw(self, data: dict[str, str]) -> None:
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        self.vault_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def set_secret(self, ref_name: str, secret_value: str) -> None:
        raw_bytes = secret_value.encode("utf-8")
        protected = _dpapi_protect(raw_bytes) if os.name == "nt" else raw_bytes
        store = self._load_raw()
        store[ref_name] = base64.b64encode(protected).decode("ascii")
        self._save_raw(store)

    def get_secret(self, ref_name: str) -> str | None:
        store = self._load_raw()
        encoded = store.get(ref_name)
        if not encoded:
            return None
        protected = base64.b64decode(encoded.encode("ascii"))
        plain = _dpapi_unprotect(protected) if os.name == "nt" else protected
        return plain.decode("utf-8")

    def delete_secret(self, ref_name: str) -> bool:
        store = self._load_raw()
        if ref_name not in store:
            return False
        del store[ref_name]
        self._save_raw(store)
        return True

    def list_references(self) -> list[str]:
        return sorted(self._load_raw().keys())
