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

    item_id: str
    source_name: str
    source_full_name: str
    short_name: str
    target_name: str
    target_full_name: str
    value: str
    source_page_number: int
    target_page_number: int


@dataclass(frozen=True)
class WriteCandidateItem:
    """Describe one candidate field that the user may review in the UI."""

    item_id: str
    group_label: str
    source_name: str
    source_full_name: str
    value: str
    source_page_number: int
    target_name: str | None
    target_full_name: str | None
    target_page_number: int | None
    status: str
    status_note: str
    selected_by_default: bool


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
    candidate_items: list[WriteCandidateItem]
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
    # Extract the source values and target widgets first; every later step is
    # just classifying which source values can safely be written into which target.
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

    target_fields_by_full_name = {field.full_name: field for field in target_fields}
    unique_target_by_name = {
        field.name: field for field in target_fields if field.name in unique_matched
    }
    target_full_names = set(target_fields_by_full_name)
    candidate_items: list[WriteCandidateItem] = []
    skipped_source_records: list[tuple[str, str]] = []

    for index, record in enumerate(source_records, start=1):
        item_id = f"candidate-{index}"
        group_label = f"Source page {record.page_number}"
        # Prefer exact full-name matches because they preserve the PDF section
        # path and avoid mixing up repeated short names on different pages.
        if record.full_name in target_full_names:
            target_field = target_fields_by_full_name[record.full_name]
            candidate_items.append(
                WriteCandidateItem(
                    item_id=item_id,
                    group_label=group_label,
                    source_name=record.name,
                    source_full_name=record.full_name,
                    value=record.value,
                    source_page_number=record.page_number,
                    target_name=target_field.name,
                    target_full_name=target_field.full_name,
                    target_page_number=target_field.page_number,
                    status="ready",
                    status_note="Exact full-name match",
                    selected_by_default=True,
                )
            )
        # If only one target field has this short name, the match is still safe.
        elif record.name in unique_matched:
            target_field = unique_target_by_name[record.name]
            candidate_items.append(
                WriteCandidateItem(
                    item_id=item_id,
                    group_label=group_label,
                    source_name=record.name,
                    source_full_name=record.full_name,
                    value=record.value,
                    source_page_number=record.page_number,
                    target_name=target_field.name,
                    target_full_name=target_field.full_name,
                    target_page_number=target_field.page_number,
                    status="ready",
                    status_note="Unique short-name match",
                    selected_by_default=True,
                )
            )
        # No match means the value can be shown to the learner, but it should not
        # be written because there is no destination field.
        elif record.name not in matched:
            candidate_items.append(
                WriteCandidateItem(
                    item_id=item_id,
                    group_label=group_label,
                    source_name=record.name,
                    source_full_name=record.full_name,
                    value=record.value,
                    source_page_number=record.page_number,
                    target_name=None,
                    target_full_name=None,
                    target_page_number=None,
                    status="unmatched",
                    status_note="No target field matched this source field",
                    selected_by_default=False,
                )
            )
        else:
            # Duplicate target names are intentionally left for review. Writing
            # one value into multiple ambiguous widgets would be risky.
            duplicate_widgets = duplicated_matched.get(record.name, [])
            skipped_source_records.append((record.name, record.full_name))
            note = f"{len(duplicate_widgets)} target widgets share this short name"
            candidate_items.append(
                WriteCandidateItem(
                    item_id=item_id,
                    group_label=group_label,
                    source_name=record.name,
                    source_full_name=record.full_name,
                    value=record.value,
                    source_page_number=record.page_number,
                    target_name=record.name,
                    target_full_name=None,
                    target_page_number=None,
                    status="duplicate-target",
                    status_note=note,
                    selected_by_default=False,
                )
            )

    write_values, written_items = build_write_values_from_candidates(candidate_items)

    return SectionAwareWritePlan(
        source_fields=source_fields,
        source_records=source_records,
        target_fields=target_fields,
        matched=matched,
        unmatched=unmatched,
        unique_matched=unique_matched,
        duplicated_matched=duplicated_matched,
        candidate_items=candidate_items,
        write_values=write_values,
        written_items=written_items,
        skipped_source_records=skipped_source_records,
    )


def build_write_values_from_candidates(
    candidate_items: list[WriteCandidateItem],
    selected_item_ids: set[str] | None = None,
) -> tuple[dict[str, str], list[SectionAwareWriteItem]]:
    """Build the final write payload from user-selected candidate items."""
    write_values: dict[str, str] = {}
    written_items: list[SectionAwareWriteItem] = []

    for item in candidate_items:
        # Only ready candidates with complete target metadata can become write
        # actions. The UI may pass selected_item_ids to narrow this further.
        if item.status != "ready":
            continue
        if selected_item_ids is not None and item.item_id not in selected_item_ids:
            continue
        if item.target_name is None or item.target_full_name is None:
            continue
        if item.target_page_number is None:
            continue

        target_key = (
            item.target_full_name
            if item.source_full_name == item.target_full_name
            else item.target_name
        )
        # Full names are safest when the source and target paths match exactly;
        # otherwise the writer uses the unique short target name.
        write_values[target_key] = item.value
        written_items.append(
            SectionAwareWriteItem(
                item_id=item.item_id,
                source_name=item.source_name,
                source_full_name=item.source_full_name,
                short_name=item.source_name,
                target_name=target_key,
                target_full_name=item.target_full_name,
                value=item.value,
                source_page_number=item.source_page_number,
                target_page_number=item.target_page_number,
            )
        )

    return write_values, written_items
