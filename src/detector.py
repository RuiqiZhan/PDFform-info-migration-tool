"""PDF type detection helpers."""

from __future__ import annotations

import argparse
from pathlib import Path


def _read_pdf_bytes(pdf_path: Path) -> bytes:
    """Read a PDF file as bytes after basic validation."""
    if pdf_path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {pdf_path}")
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    return pdf_path.read_bytes()


def detect_pdf_type(pdf_path: str | Path) -> str:
    """Detect whether a PDF looks like an AcroForm, XFA, or static PDF."""
    path = Path(pdf_path)
    raw_bytes = _read_pdf_bytes(path)

    # PDFs advertise their form technology in object dictionaries. A simple byte
    # scan is enough here because we only need a quick high-level classification.
    if b"/XFA" in raw_bytes:
        return "xfa"
    if b"/AcroForm" in raw_bytes or b"/Fields" in raw_bytes:
        return "acroform"
    return "static"


def is_fillable_pdf(pdf_path: str | Path) -> bool:
    """Return True when the PDF appears to be fillable."""
    return detect_pdf_type(pdf_path) in {"acroform", "xfa"}


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line parser for detector.py."""
    parser = argparse.ArgumentParser(
        description="Detect whether a PDF is fillable and identify its type."
    )
    parser.add_argument(
        "pdf_paths",
        nargs="*",
        help="One or more PDF files to inspect. Defaults to data/source.pdf and data/target.pdf.",
    )
    return parser


def main() -> int:
    """Run PDF type detection from the command line."""
    parser = build_parser()
    args = parser.parse_args()

    # Default to the sample pair used by the rest of the project so learners can
    # run this script without memorizing test file paths.
    pdf_paths = args.pdf_paths or ["data/source.pdf", "data/target.pdf"]

    for pdf_path in pdf_paths:
        pdf_type = detect_pdf_type(pdf_path)
        fillable = "yes" if pdf_type in {"acroform", "xfa"} else "no"
        print(f"{pdf_path}: type={pdf_type}, fillable={fillable}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
