"""PDF field extraction helpers."""

from __future__ import annotations

from pathlib import Path


def extract_fields(pdf_path: str | Path) -> dict[str, str]:
    """Return a placeholder field dictionary for the given PDF."""
    path = Path(pdf_path)
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {path}")

    # Day-one scaffold: real extraction logic will be added in milestone M3.
    return {}
