"""CLI entry point for the PDF form migration engine."""

from __future__ import annotations

import argparse

from src.detector import detect_pdf_type
from src.extractor import extract_fields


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
    parser.add_argument(
        "--extract-only",
        action="store_true",
        help="Extract readable source values and print them instead of running the full pipeline.",
    )
    parser.add_argument(
        "--include-empty",
        action="store_true",
        help="When used with --extract-only, include empty leaf fields in the output.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="When used with --extract-only, only print the first N extracted fields.",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "xfa", "widgets"),
        default="auto",
        help="When used with --extract-only, choose which storage layer to inspect.",
    )
    return parser


def main() -> int:
    """Run the CLI."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.old_pdf or not args.new_pdf:
        parser.print_help()
        return 0

    if args.extract_only:
        pdf_type = detect_pdf_type(args.old_pdf)
        print(f"Source PDF type: {pdf_type}")
        fields = extract_fields(
            args.old_pdf,
            include_empty=args.include_empty,
            source=args.source,
        )
        if args.source == "widgets":
            label = "non-empty widget values"
        else:
            label = "all leaf fields" if args.include_empty else "non-empty field values"
        print(f"Extracted {len(fields)} {label} from {args.old_pdf}")

        items = list(fields.items())
        if args.limit is not None:
            items = items[: args.limit]
            print(f"Showing first {len(items)} fields")

        for key, value in items:
            print(f"{key} = {value}")
        return 0

    print("PDF form migration engine scaffold is ready.")
    print(f"Old PDF: {args.old_pdf}")
    print(f"New PDF: {args.new_pdf}")
    print(f"Output PDF: {args.output}")
    print("Pipeline implementation will be added in later milestones.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
