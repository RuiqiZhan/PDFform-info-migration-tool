"""Section-aware matching helpers shared by the CLI and UI."""

from __future__ import annotations

from dataclasses import dataclass

from .extractor import WidgetFieldInfo, extract_fields, extract_widget_field_records
from .writer import (
    TargetFieldInfo,
    build_page_coverage_report,
    build_source_target_match_report,
    list_target_fields,
    split_unambiguous_and_duplicated_fields,
)


@dataclass(frozen=True)
class SectionAwareWriteItem:
    """Describe one source-to-target write action."""

    short_name: str
    target_name: str
    value: str


@dataclass(frozen=True)
class SectionAwareWritePlan:
    """Bundle the matching results needed by both the CLI and UI."""

    source_fields: dict[str, str]
    source_records: list[WidgetFieldInfo]
    target_fields: list[TargetFieldInfo]
    matched: list[str]
    unmatched: list[str]
    unique_matched: list[str]
    duplicated_matched: dict[str, list[TargetFieldInfo]]
    write_values: dict[str, str]
    written_items: list[SectionAwareWriteItem]
    skipped_source_records: list[tuple[str, str]]

    @property
    def source_relevant_pages(self) -> list[int]:
        """Return source page numbers that contain written or previewed values."""
        return sorted({record.page_number for record in self.source_records})

    @property
    def target_relevant_pages(self) -> list[int]:
        """Return target page numbers that contain matched fields."""
        coverage = build_page_coverage_report(set(self.matched), self.target_fields)
        return sorted(coverage)

    @property
    def written_target_pages(self) -> list[int]:
        """Return target page numbers that contain fields I actually wrote."""
        written_names = {item.target_name for item in self.written_items}
        return sorted(
            {
                field.page_number
                for field in self.target_fields
                if field.full_name in written_names or field.name in written_names
            }
        )


def build_section_aware_write_plan(
    source_pdf: str,
    target_pdf: str,
) -> SectionAwareWritePlan:
    """Build the shared section-aware write plan."""
    source_fields = extract_fields(source_pdf, source="widgets")
    source_records = extract_widget_field_records(source_pdf)
    target_fields = list_target_fields(target_pdf)
    target_field_names = {field.name for field in target_fields}
    matched, unmatched = build_source_target_match_report(
        set(source_fields), target_field_names
    )
    unique_matched, duplicated_matched = split_unambiguous_and_duplicated_fields(
        set(matched), target_fields
    )

    target_full_names = {field.full_name for field in target_fields}
    write_values: dict[str, str] = {}
    written_items: list[SectionAwareWriteItem] = []
    skipped_source_records: list[tuple[str, str]] = []

    for record in source_records:
        if record.name not in matched:
            continue

        if record.full_name in target_full_names:
            write_values[record.full_name] = record.value
            written_items.append(
                SectionAwareWriteItem(record.name, record.full_name, record.value)
            )
        elif record.name in unique_matched:
            write_values[record.name] = record.value
            written_items.append(
                SectionAwareWriteItem(record.name, record.name, record.value)
            )
        else:
            skipped_source_records.append((record.name, record.full_name))

    return SectionAwareWritePlan(
        source_fields=source_fields,
        source_records=source_records,
        target_fields=target_fields,
        matched=matched,
        unmatched=unmatched,
        unique_matched=unique_matched,
        duplicated_matched=duplicated_matched,
        write_values=write_values,
        written_items=written_items,
        skipped_source_records=skipped_source_records,
    )
