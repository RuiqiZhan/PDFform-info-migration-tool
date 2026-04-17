"""PDF field extraction helpers."""

from __future__ import annotations

import argparse
import re
import zlib
from pathlib import Path

try:
    from .detector import detect_pdf_type
except ImportError:
    from detector import detect_pdf_type

_XFA_ARRAY_PATTERN = re.compile(rb"/XFA\s*\[(.*?)\]", re.DOTALL)
_XFA_PACKET_PATTERN = re.compile(rb"\(([^)]+)\)\s+(\d+)\s+(\d+)\s+R")
_OBJECT_PATTERN_TEMPLATE = rb"(?m)^%d\s+%d\s+obj\b"
_PDF_OBJECT_PATTERN = re.compile(rb"(?ms)^(\d+)\s+(\d+)\s+obj\b(.*?)endobj")
_PDF_LITERAL_STRING_PATTERN = re.compile(rb"/([A-Za-z]+)\s*\(((?:\\.|[^\\)])*)\)")


def _read_pdf_bytes(pdf_path: str | Path) -> bytes:
    """Read a PDF file as bytes after basic validation."""
    path = Path(pdf_path)
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a PDF file, got: {path}")
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {path}")
    return path.read_bytes()


def _decode_pdf_literal(raw: bytes) -> str:
    """Decode a PDF literal string, including octal escapes and UTF-16BE names."""
    decoded = bytearray()
    index = 0

    while index < len(raw):
        byte = raw[index]
        if byte != 0x5C:
            decoded.append(byte)
            index += 1
            continue

        index += 1
        if index >= len(raw):
            break

        escaped = raw[index]
        simple_escapes = {
            ord("n"): b"\n",
            ord("r"): b"\r",
            ord("t"): b"\t",
            ord("b"): b"\b",
            ord("f"): b"\f",
            ord("("): b"(",
            ord(")"): b")",
            ord("\\"): b"\\",
        }
        if escaped in simple_escapes:
            decoded.extend(simple_escapes[escaped])
            index += 1
            continue

        if 48 <= escaped <= 55:
            octal_digits = bytes([escaped])
            index += 1
            for _ in range(2):
                if index < len(raw) and 48 <= raw[index] <= 55:
                    octal_digits += bytes([raw[index]])
                    index += 1
                else:
                    break
            decoded.append(int(octal_digits, 8))
            continue

        decoded.append(escaped)
        index += 1

    decoded_bytes = bytes(decoded)
    if decoded_bytes.startswith(b"\xfe\xff"):
        return decoded_bytes[2:].decode("utf-16-be", errors="replace")
    return decoded_bytes.decode("latin1", errors="replace")


def _extract_object_bytes(pdf_bytes: bytes, object_id: int, generation: int) -> bytes:
    """Return the decompressed bytes for a referenced PDF stream object."""
    pattern = re.compile(_OBJECT_PATTERN_TEMPLATE % (object_id, generation))
    match = pattern.search(pdf_bytes)
    if not match:
        raise ValueError(f"PDF object {object_id} {generation} not found.")

    stream_marker = pdf_bytes.find(b"stream", match.end())
    if stream_marker == -1:
        raise ValueError(f"PDF object {object_id} {generation} has no stream.")

    stream_start = stream_marker + len(b"stream")
    if pdf_bytes[stream_start : stream_start + 2] == b"\r\n":
        stream_start += 2
    elif pdf_bytes[stream_start : stream_start + 1] in {b"\r", b"\n"}:
        stream_start += 1

    stream_end = pdf_bytes.find(b"endstream", stream_start)
    if stream_end == -1:
        raise ValueError(f"PDF object {object_id} {generation} has no endstream.")

    stream_bytes = pdf_bytes[stream_start:stream_end].rstrip(b"\r\n")
    return zlib.decompress(stream_bytes)


def extract_xfa_packets(pdf_path: str | Path) -> dict[str, bytes]:
    """Extract named XFA packets from a PDF as decompressed bytes."""
    pdf_bytes = _read_pdf_bytes(pdf_path)
    xfa_match = _XFA_ARRAY_PATTERN.search(pdf_bytes)
    if not xfa_match:
        raise ValueError(f"No XFA packet array found in PDF: {pdf_path}")

    packets: dict[str, bytes] = {}
    for name_bytes, object_id_bytes, generation_bytes in _XFA_PACKET_PATTERN.findall(
        xfa_match.group(1)
    ):
        packet_name = name_bytes.decode("utf-8")
        object_id = int(object_id_bytes)
        generation = int(generation_bytes)
        packets[packet_name] = _extract_object_bytes(pdf_bytes, object_id, generation)

    if not packets:
        raise ValueError(f"XFA packet array was present but empty in PDF: {pdf_path}")

    return packets


def extract_widget_fields(pdf_path: str | Path) -> dict[str, str]:
    """Extract widget annotation values stored in PDF object dictionaries."""
    pdf_bytes = _read_pdf_bytes(pdf_path)
    fields: dict[str, str] = {}

    for _, _, object_body in _PDF_OBJECT_PATTERN.findall(pdf_bytes):
        if b"/Subtype /Widget" not in object_body or b"/V " not in object_body:
            continue

        properties = {
            key.decode("ascii"): _decode_pdf_literal(value)
            for key, value in _PDF_LITERAL_STRING_PATTERN.findall(object_body)
            if key in {b"T", b"TU", b"V", b"NM"}
        }

        value = properties.get("V", "").strip()
        if not value:
            continue

        field_name = properties.get("NM") or properties.get("T") or properties.get("TU")
        if not field_name:
            continue

        fields[field_name] = value

    return dict(sorted(fields.items()))


# NOTE:
# The XFA datasets helpers and extractor are intentionally commented out for now.
# During day-two testing on data/source.pdf, I confirmed that the personal
# values I needed were not stored in the XFA datasets packet. The useful
# filled values were instead found in widget annotation /V entries.
#
# def _strip_namespace(tag: str) -> str:
#     """Return the local name for an XML tag."""
#     if "}" in tag:
#         return tag.split("}", 1)[1]
#     return tag
#
#
# def _format_field_path(path_parts: tuple[str, ...]) -> str:
#     """Convert XML path parts into a dotted field path."""
#     return ".".join(path_parts[2:])
#
#
# def _flatten_xfa_data(
#     element: ET.Element,
#     path_parts: tuple[str, ...] = (),
#     node_name: str | None = None,
#     include_empty: bool = False,
# ) -> dict[str, str]:
#     """Flatten non-empty leaf XML values into dotted field paths."""
#     current_name = node_name or _strip_namespace(element.tag)
#     current_path = path_parts + (current_name,)
#     children = list(element)
#
#     if not children:
#         value = (element.text or "").strip()
#         if not value and not include_empty:
#             return {}
#         return {_format_field_path(current_path): value}
#
#     grouped: dict[str, list[ET.Element]] = {}
#     for child in children:
#         grouped.setdefault(_strip_namespace(child.tag), []).append(child)
#
#     flattened: dict[str, str] = {}
#     for child_name, siblings in grouped.items():
#         for index, child in enumerate(siblings, start=1):
#             if len(siblings) > 1:
#                 flattened.update(
#                     _flatten_xfa_data(
#                         child,
#                         current_path,
#                         node_name=f"{child_name}[{index}]",
#                         include_empty=include_empty,
#                     )
#                 )
#             else:
#                 flattened.update(
#                     _flatten_xfa_data(
#                         child, current_path, include_empty=include_empty
#                     )
#                 )
#     return flattened
#
#
# def extract_xfa_fields(
#     pdf_path: str | Path, include_empty: bool = False
# ) -> dict[str, str]:
#     """Extract leaf values from the XFA datasets packet."""
#     packets = extract_xfa_packets(pdf_path)
#
#     import xml.etree.ElementTree as ET
#
#     datasets_xml = packets.get("datasets")
#     if not datasets_xml:
#         raise ValueError(f"No XFA datasets packet found in PDF: {pdf_path}")
#
#     root = ET.fromstring(datasets_xml)
#     flattened = _flatten_xfa_data(root, include_empty=include_empty)
#     return dict(sorted(flattened.items()))


def extract_fields(
    pdf_path: str | Path,
    include_empty: bool = False,
    source: str = "auto",
) -> dict[str, str]:
    """Extract field values from a supported PDF type."""
    pdf_type = detect_pdf_type(pdf_path)

    if source == "xfa":
        raise NotImplementedError(
            "XFA field extraction is currently commented out. "
            "Day-two testing showed that the sample PDF stores useful values "
            "in widget annotation /V entries instead."
        )

    if source == "widgets":
        return extract_widget_fields(pdf_path)

    if pdf_type == "xfa":
        return extract_widget_fields(pdf_path)
    if pdf_type == "acroform":
        raise NotImplementedError("AcroForm extraction is not implemented yet.")
    raise ValueError(f"Static PDFs are not supported for extraction: {pdf_path}")


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line parser for extractor.py."""
    parser = argparse.ArgumentParser(
        description="Extract field values from a supported PDF."
    )
    parser.add_argument(
        "pdf_path",
        nargs="?",
        default="data/source.pdf",
        help="Path to a source PDF. Defaults to data/source.pdf.",
    )
    parser.add_argument(
        "--show-packets",
        action="store_true",
        help="Print the XFA packet names discovered in the PDF.",
    )
    parser.add_argument(
        "--include-empty",
        action="store_true",
        help="Include empty leaf fields in the extraction output.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only print the first N extracted fields.",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "xfa", "widgets"),
        default="auto",
        help="Choose which storage layer to inspect. Defaults to auto.",
    )
    return parser


def main() -> int:
    """Run extraction from the command line."""
    parser = build_parser()
    args = parser.parse_args()

    pdf_type = detect_pdf_type(args.pdf_path)
    print(f"{args.pdf_path}: type={pdf_type}")

    if args.show_packets:
        packets = extract_xfa_packets(args.pdf_path)
        print("XFA packets:", ", ".join(packets))

    fields = extract_fields(
        args.pdf_path,
        include_empty=args.include_empty,
        source=args.source,
    )
    if args.source == "widgets":
        label = "non-empty widget values"
    else:
        label = "all leaf fields" if args.include_empty else "non-empty field values"
    print(f"Extracted {len(fields)} {label}")

    items = list(fields.items())
    if args.limit is not None:
        items = items[: args.limit]
        print(f"Showing first {len(items)} fields")

    for key, value in items:
        print(f"{key} = {value}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
