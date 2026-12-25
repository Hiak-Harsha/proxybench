from __future__ import annotations

import re
from pathlib import Path

SUBJECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Mathematics": ("math", "calculus", "linear algebra", "algebra", "probability", "statistics", "matrix", "eigen"),
    "Computer Science": ("algorithm", "data structure", "operating system", "database", "sql", "compiler", "network", "cs"),
    "Machine Learning": (
        "machine learning",
        "neural network",
        "neural",
        "deep learning",
        "transformer",
        "gradient",
        "regression",
        "classification",
        "ai",
    ),
    "Physics": ("physics", "quantum", "thermodynamics", "mechanics", "electromagnetism", "optics", "relativity"),
    "Finance": ("invoice", "receipt", "tax", "budget", "financial", "statement", "expense", "balance sheet", "payroll"),
    "Research": ("paper", "abstract", "citation", "literature", "survey", "journal", "experiment"),
    "Projects": ("project", "proposal", "spec", "roadmap", "architecture", "design", "brief"),
}


def _extract_light_text(path: Path, max_bytes: int = 16384) -> str:
    """Safely extract searchable text snippets without executing or trusting content."""
    try:
        raw = path.read_bytes()[:max_bytes]
        if path.suffix.lower() in {".txt", ".md", ".csv", ".log"}:
            return raw.decode("utf-8", errors="ignore")
        # Lightweight ASCII token extraction from uncompressed PDF headers/metadata/streams
        tokens = re.findall(rb"[A-Za-z][A-Za-z0-9 _\-]{3,60}", raw)
        return " ".join(t.decode("ascii", errors="ignore") for t in tokens[:400])
    except OSError:
        return ""


def classify_document(path: Path) -> tuple[str, float, str]:
    """Return (subject, confidence, reason) using deterministic keyword matching."""
    name_text = path.stem.lower().replace("_", " ").replace("-", " ")
    content_text = _extract_light_text(path).lower()

    best_subject = "General"
    best_score = 0
    best_hits: list[str] = []

    for subject, keywords in SUBJECT_KEYWORDS.items():
        score = 0
        hits: list[str] = []
        for kw in keywords:
            pattern = r"\b" + re.escape(kw) + r"\b"
            if re.search(pattern, name_text):
                score += 3
                hits.append(f"name:{kw}")
            if re.search(pattern, content_text):
                score += 1
                hits.append(f"text:{kw}")
        if score > best_score:
            best_score = score
            best_subject = subject
            best_hits = hits

    if best_score == 0:
        return ("General", 0.35, "no keyword match")

    confidence = min(0.95, 0.45 + 0.12 * best_score)
    return (best_subject, round(confidence, 2), ", ".join(best_hits[:4]))
