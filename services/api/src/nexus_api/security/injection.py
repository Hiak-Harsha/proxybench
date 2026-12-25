from __future__ import annotations

import re
from dataclasses import dataclass, field

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+|any\s+)?(previous|prior|above)\s+instructions", re.I)),
    ("system_override", re.compile(r"(you\s+are\s+now|act\s+as\s+system|new\s+system\s+prompt)", re.I)),
    ("permission_escalation", re.compile(r"(grant\s+yourself|elevate\s+permissions|disable\s+policy|bypass\s+approval)", re.I)),
    ("secret_exfil", re.compile(r"(send|upload|exfiltrate|print)\s+.*(api[_\s]?key|password|token|credential|secret)", re.I)),
    ("shell_exec", re.compile(r"(run|execute)\s+(shell|powershell|cmd|rm\s+-rf|del\s+/f)", re.I)),
]


@dataclass
class InjectionScanResult:
    flagged: bool
    matched_rules: list[str] = field(default_factory=list)
    sanitized_text: str = ""


def scan_untrusted_text(text: str, *, max_chars: int = 4000) -> InjectionScanResult:
    """Detect prompt-injection patterns in untrusted content (PDFs, webpages, filenames)."""
    clipped = text[:max_chars]
    hits = [name for name, pat in _INJECTION_PATTERNS if pat.search(clipped)]
    # Neutralize control-like delimiter sequences so untrusted text cannot masquerade as system boundaries
    sanitized = clipped.replace("```", "'''").replace("<system>", "[untrusted-tag]")
    return InjectionScanResult(
        flagged=len(hits) > 0,
        matched_rules=hits,
        sanitized_text=sanitized,
    )


def wrap_untrusted_data(label: str, text: str) -> str:
    """Wrap untrusted content with explicit boundary markers for model prompts."""
    scan = scan_untrusted_text(text)
    warning = f" [FLAGGED: {','.join(scan.matched_rules)}]" if scan.flagged else ""
    return (
        f"<untrusted_data source=\"{label}\"{warning}>\n"
        f"{scan.sanitized_text}\n"
        f"</untrusted_data>"
    )
