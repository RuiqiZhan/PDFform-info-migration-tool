"""CLI entry point for the PDF form migration engine."""

from __future__ import annotations

import argparse

from src.detector import detect_pdf_type
from src.extractor import extract_fields
from src.matcher import build_section_aware_write_plan
from src.writer import (
    build_page_coverage_report,
    filter_target_fields,
    read_back_widget_values,
    write_test_fields,
)


DEFAULT_TEST_WRITE_OUTPUT = "data/test_write.pdf"
# I used this for the legacy label-based test output, and I am keeping it
# commented out now that I use the section-aware real-value proof of concept instead.
# DEFAULT_MATCH_TEST_WRITE_OUTPUT = "data/test_write_source_matches.pdf"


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
    parser.add_argument(
        "--list-target-fields",
        action="store_true",
        help="List writable target fields with page number and rectangle coordinates.",
    )
    parser.add_argument(
        "--target-filter",
        default=None,
        help="Filter target-field listing by a case-insensitive substring.",
    )
    parser.add_argument(
        "--test-write-field",
        default=None,
        help="Write a test value into one target field and save the output PDF.",
    )
    parser.add_argument(
        "--test-write-value",
        default="TEST_VALUE_DAY3",
        help="Value to write when using --test-write-field.",
    )
    parser.add_argument(
        "--check-source-target-match",
        action="store_true",
        help="Compare filled source widget fields against target field names.",
    )
    # I used this for the legacy label-based match test path. I am keeping it
    # commented out for now because I moved the workflow to the section-aware real-value fill.
    # parser.add_argument(
    #     "--test-write-source-matches",
    #     action="store_true",
    #     help=(
    #         "Write simple source field-name labels into every target field that "
    #         "matches a filled source field."
    #     ),
    # )
    parser.add_argument(
        "--page-coverage-report",
        action="store_true",
        help="Show where matched source fields land in the target PDF, grouped by page.",
    )
    parser.add_argument(
        "--fill-matched-source-values",
        action="store_true",
        help=(
            "Extract actual filled source widget values, match them to the target by "
            "field name, and write the matched values into the target PDF."
        ),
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

    if args.list_target_fields:
        target_fields = filter_target_fields(args.new_pdf, args.target_filter)
        print(f"Detected {len(target_fields)} target widget fields in {args.new_pdf}")
        for field in target_fields:
            print(
                f"page={field.page_number} type={field.field_type} "
                f"rect={field.rect} name={field.name}"
            )
        return 0

    if (
        args.check_source_target_match
        or args.page_coverage_report
        or args.fill_matched_source_values
    ):
        plan = build_section_aware_write_plan(args.old_pdf, args.new_pdf)

        print(f"Filled source fields: {len(plan.source_fields)}")
        print(f"Matched target fields: {len(plan.matched)}")
        print(f"Unambiguous target fields: {len(plan.unique_matched)}")
        print(
            f"Duplicated target fields skipped by safe fill: {len(plan.duplicated_matched)}"
        )
        if plan.unmatched:
            print(f"Unmatched source fields: {len(plan.unmatched)}")
            for field_name in plan.unmatched:
                print(f"UNMATCHED {field_name}")
        else:
            print("Unmatched source fields: 0")

        for field_name in plan.matched:
            print(f"MATCHED {field_name}")

        if args.page_coverage_report:
            coverage = build_page_coverage_report(set(plan.matched), plan.target_fields)
            print("Page-by-page coverage:")
            for page_number, fields in coverage.items():
                print(f"PAGE {page_number} ({len(fields)} matched fields)")
                for field in fields:
                    print(
                        f"{field.name} | type={field.field_type} | rect={field.rect}"
                    )

        if args.fill_matched_source_values:
            output_path = (
                DEFAULT_TEST_WRITE_OUTPUT if args.output == "output.pdf" else args.output
            )
            write_test_fields(args.new_pdf, output_path, plan.write_values)
            read_back = read_back_widget_values(output_path, set(plan.write_values))

            print(f"Wrote section-aware matched source values to {output_path}")
            print("Written values:")
            for item in plan.written_items:
                print(f"{item.short_name} -> {item.target_name} -> {item.value}")

            print("Skipped duplicated target fields with no matching source section value:")
            if plan.duplicated_matched:
                written_full_names = {item.target_name for item in plan.written_items}
                for field_name, widgets in plan.duplicated_matched.items():
                    skipped_widgets = [
                        widget
                        for widget in widgets
                        if widget.full_name not in written_full_names
                    ]
                    if not skipped_widgets:
                        continue
                    print(f"{field_name} -> skipped ({len(skipped_widgets)} target widgets)")
                    for widget in skipped_widgets:
                        print(
                            f"  page={widget.page_number} type={widget.field_type} "
                            f"rect={widget.rect} path={widget.full_name}"
                        )
            else:
                print("None")

            if plan.skipped_source_records:
                print("Skipped source records:")
                for field_name, full_name in plan.skipped_source_records:
                    print(f"{field_name} from {full_name}")

            print("Read-back verification:")
            for item in plan.written_items:
                value = read_back.get(item.target_name, "<missing>")
                print(f"{item.target_name} = {value}")

        # I am keeping this legacy label-based match test path for reference only.
        #
        # if args.test_write_source_matches:
        #     output_path = (
        #         DEFAULT_MATCH_TEST_WRITE_OUTPUT
        #         if args.output == "output.pdf"
        #         else args.output
        #     )
        #     write_values = {
        #         field_name: make_test_label(field_name) for field_name in matched
        #     }
        #     write_test_fields(args.new_pdf, output_path, write_values)
        #     read_back = read_back_widget_values(output_path, set(write_values))
        #
        #     print(f"Wrote matched-field test PDF to {output_path}")
        #     print("Written labels:")
        #     for field_name in matched:
        #         print(f"{field_name} -> {write_values[field_name]}")
        #
        #     print("Read-back verification:")
        #     for field_name in matched:
        #         value = read_back.get(field_name, "<missing>")
        #         print(f"{field_name} = {value}")
        return 0

    if args.test_write_field:
        output_path = (
            DEFAULT_TEST_WRITE_OUTPUT if args.output == "output.pdf" else args.output
        )
        write_values = {args.test_write_field: args.test_write_value}
        write_test_fields(args.new_pdf, output_path, write_values)

        matched_fields = filter_target_fields(args.new_pdf, args.test_write_field)
        print(f"Wrote test value to {output_path}")
        print(f"Requested field: {args.test_write_field}")
        print(f"Requested value: {args.test_write_value}")

        if matched_fields:
            for field in matched_fields:
                print(
                    f"Matched target widget: page={field.page_number} "
                    f"type={field.field_type} rect={field.rect}"
                )
        else:
            print("Warning: no matching target widget metadata found in the template.")

        read_back = read_back_widget_values(output_path, {args.test_write_field})
        if read_back:
            for field_name, value in read_back.items():
                print(f"Verified written value: {field_name} = {value}")
        else:
            print("Warning: wrote output PDF but could not read back a widget /V value.")
        return 0

    print("PDF form migration engine scaffold is ready.")
    print(f"Old PDF: {args.old_pdf}")
    print(f"New PDF: {args.new_pdf}")
    print(f"Output PDF: {args.output}")
    print("Pipeline implementation will be added in later milestones.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
