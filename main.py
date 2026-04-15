"""CLI entry point for the PDF form migration engine."""

from __future__ import annotations

import argparse


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level command-line parser."""
    parser = argparse.ArgumentParser(
        description="Migrate customer-entered data from an old PDF form into a new template."
    )
    parser.add_argument("old_pdf", nargs="?", help="Path to the old filled PDF form.")
    parser.add_argument("new_pdf", nargs="?", help="Path to the new blank PDF template.")
    parser.add_argument(
        "--output",
        default="output.pdf",
        help="Path for the populated output PDF. Defaults to output.pdf.",
    )
    return parser


def main() -> int:
    """Run the CLI."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.old_pdf or not args.new_pdf:
        parser.print_help()
        return 0

    print("PDF form migration engine scaffold is ready.")
    print(f"Old PDF: {args.old_pdf}")
    print(f"New PDF: {args.new_pdf}")
    print(f"Output PDF: {args.output}")
    print("Pipeline implementation will be added in later milestones.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
