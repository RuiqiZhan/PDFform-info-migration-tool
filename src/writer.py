"""PDF target-field inspection and writing helpers."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pypdf import PdfReader, PdfWriter
from pypdf.generic import BooleanObject, NameObject


@dataclass(frozen=True)
class TargetFieldInfo:
    """Describe one writable widget on the target PDF."""

    name: str
    full_name: str
    page_number: int
    field_type: str
    rect: tuple[float, float, float, float] | None


def _open_pdf_reader(pdf_path: str | Path) -> PdfReader:
    """Open a PDF and decrypt it with the empty password when needed."""
    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        decrypt_result = reader.decrypt("")
        if decrypt_result == 0:
            raise ValueError(f"Unable to decrypt PDF with empty password: {pdf_path}")
    return reader


def _normalize_rect(
    rect: Iterable[float | int | str] | None,
) -> tuple[float, float, float, float] | None:
    """Convert a PDF rectangle array into a plain tuple."""
    if rect is None:
        return None

    try:
        values = tuple(float(value) for value in rect)
    except TypeError:
        return None

    if len(values) != 4:
        return None
    return values


def _build_field_path(field_object: Any) -> str:
    """Return the fully-qualified field path by walking /Parent links."""
    parts: list[str] = []
    current: Any = field_object

    while current is not None:
        title = current.get("/T")
        if title:
            parts.append(str(title))
        parent = current.get("/Parent")
        current = parent.get_object() if parent else None

    return ".".join(reversed(parts))


def list_target_fields(pdf_path: str | Path) -> list[TargetFieldInfo]:
    """Return visible widget fields with their page placement."""
    reader = _open_pdf_reader(pdf_path)
    fields: list[TargetFieldInfo] = []

    for page_number, page in enumerate(reader.pages, start=1):
        annots = page.get("/Annots")
        if annots is None:
            continue

        for annot_ref in annots.get_object():
            annot = annot_ref.get_object()
            name = annot.get("/T")
            if not name:
                continue

            fields.append(
                TargetFieldInfo(
                    name=str(name),
                    full_name=_build_field_path(annot) or str(name),
                    page_number=page_number,
                    field_type=str(annot.get("/FT", "")),
                    rect=_normalize_rect(annot.get("/Rect")),
                )
            )

    return fields


def filter_target_fields(
    pdf_path: str | Path,
    query: str | None = None,
) -> list[TargetFieldInfo]:
    """Filter target fields by a case-insensitive name match."""
    fields = list_target_fields(pdf_path)
    if not query:
        return fields

    needle = query.lower()
    return [field for field in fields if needle in field.name.lower()]


def write_test_fields(
    template_path: str | Path,
    output_path: str | Path,
    values: dict[str, str],
) -> None:
    """Write one or more values into an AcroForm PDF and save a copy."""
    reader = _open_pdf_reader(template_path)
    writer = PdfWriter()
    writer.append(reader)

    writer.set_need_appearances_writer(True)
    root: Any = writer._root_object
    acro_form = root.get("/AcroForm")
    if acro_form is not None:
        acro_form_obj = acro_form.get_object()
        acro_form_obj[NameObject("/NeedAppearances")] = BooleanObject(True)

    for page in writer.pages:
        writer.update_page_form_field_values(
            page,
            values,
            auto_regenerate=False,
        )

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    if output_file.exists():
        output_file.unlink()
    with output_file.open("wb") as handle:
        writer.write(handle)


def read_back_widget_values(
    pdf_path: str | Path,
    field_names: set[str] | None = None,
) -> dict[str, str]:
    """Read widget /V values back from a PDF for quick verification."""
    reader = _open_pdf_reader(pdf_path)
    values: dict[str, str] = {}

    for page in reader.pages:
        annots = page.get("/Annots")
        if annots is None:
            continue

        for annot_ref in annots.get_object():
            annot = annot_ref.get_object()
            name = annot.get("/T")
            if not name:
                continue

            field_name = str(name)
            full_name = _build_field_path(annot) or field_name
            if field_names and field_name not in field_names and full_name not in field_names:
                continue

            raw_value = annot.get("/V")
            if raw_value is None:
                continue

            key = full_name if field_names and full_name in field_names else field_name
            values[key] = str(raw_value)

    return values


def build_source_target_match_report(
    source_field_names: set[str],
    target_field_names: set[str],
) -> tuple[list[str], list[str]]:
    """Return sorted exact matches and source-only field names."""
    matched = sorted(source_field_names & target_field_names)
    unmatched = sorted(source_field_names - target_field_names)
    return matched, unmatched


# I used this helper for the old label-based test PDF flow. I am keeping it
# commented out because I moved the project to section-aware real-value writes.
#
# def make_test_label(field_name: str) -> str:
#     """Return a simple label for a test-filled field."""
#     if "[" in field_name:
#         return field_name.split("[", 1)[0]
#     return field_name


def build_page_coverage_report(
    matched_field_names: set[str],
    target_fields: list[TargetFieldInfo],
) -> dict[int, list[TargetFieldInfo]]:
    """Group matched target fields by page number."""
    grouped: dict[int, list[TargetFieldInfo]] = {}

    for field in target_fields:
        if field.name not in matched_field_names:
            continue
        grouped.setdefault(field.page_number, []).append(field)

    for page_number in grouped:
        grouped[page_number].sort(key=lambda item: item.name.lower())

    return dict(sorted(grouped.items()))


def split_unambiguous_and_duplicated_fields(
    matched_field_names: set[str],
    target_fields: list[TargetFieldInfo],
) -> tuple[list[str], dict[str, list[TargetFieldInfo]]]:
    """Split matched names into unique target widgets and duplicated target widgets."""
    grouped: dict[str, list[TargetFieldInfo]] = {}

    for field in target_fields:
        if field.name not in matched_field_names:
            continue
        grouped.setdefault(field.name, []).append(field)

    unique_names = sorted(
        field_name for field_name, widgets in grouped.items() if len(widgets) == 1
    )
    duplicated = {
        field_name: sorted(widgets, key=lambda item: (item.page_number, item.rect or ()))
        for field_name, widgets in grouped.items()
        if len(widgets) > 1
    }
    return unique_names, dict(sorted(duplicated.items()))
