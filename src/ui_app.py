"""Tkinter preview UI for source and target PDFs."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .matcher import (
    SectionAwareWritePlan,
    SectionAwareWriteItem,
    WriteCandidateItem,
    build_section_aware_write_plan,
    build_write_values_from_candidates,
)
from .writer import build_page_coverage_report
from .writer import write_test_fields

try:
    import fitz
except ImportError:  # pragma: no cover
    fitz = None


HighlightRect = tuple[float, float, float, float]


class HighlightItem(tuple):
    """Carry one highlight rectangle plus its candidate metadata."""

    rect: HighlightRect
    label: str
    candidate_id: str | None
    selected: bool

    def __new__(
        cls,
        rect: HighlightRect,
        label: str,
        candidate_id: str | None = None,
        selected: bool = True,
    ) -> "HighlightItem":
        return super().__new__(cls, (rect, label, candidate_id, selected))

    @property
    def rect(self) -> HighlightRect:
        return self[0]

    @property
    def label(self) -> str:
        return self[1]

    @property
    def candidate_id(self) -> str | None:
        return self[2]

    @property
    def selected(self) -> bool:
        return self[3]


class PdfPreviewPane(ttk.Frame):
    """Show relevant pages and a rendered PDF page preview."""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        highlight_fill: str,
        highlight_outline: str,
        on_page_selected: Callable[[int], None] | None = None,
        on_highlight_double_click: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(master, padding=12)
        self.title = title
        self.pdf_path: str | None = None
        self.page_details: dict[int, list[str]] = {}
        self.page_highlights: dict[int, list[HighlightItem]] = {}
        self.available_pages: list[int] = []
        self._page_image: tk.PhotoImage | None = None
        self.highlight_fill = highlight_fill
        self.highlight_outline = highlight_outline
        self.on_page_selected = on_page_selected
        self.on_highlight_double_click = on_highlight_double_click
        self.current_page_number: int | None = None
        self._rendered_highlights: list[tuple[int, int, int, int, str | None]] = []

        # Give the preview area all remaining vertical space so rendered pages
        # stay readable while the detail text remains anchored below.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(self, text=title, font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        self.summary_var = tk.StringVar(value="No file loaded.")
        ttk.Label(
            self,
            textvariable=self.summary_var,
            foreground="#4b5563",
            wraplength=420,
            justify="left",
        ).grid(row=1, column=0, sticky="we", pady=(6, 10))

        preview_frame = ttk.Frame(self)
        preview_frame.grid(row=2, column=0, sticky="nsew")
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            preview_frame,
            background="#f8fafc",
            highlightthickness=0,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_canvas.bind("<Double-1>", self._on_canvas_double_click)

        self.details = tk.Text(self, height=12, wrap="word")
        self.details.grid(row=3, column=0, sticky="nsew", pady=(12, 0))
        self.details.configure(font=("Consolas", 10))
        self.details.configure(state="disabled")

    def set_document(
        self,
        pdf_path: str,
        pages: list[int],
        page_details: dict[int, list[str]],
        page_highlights: dict[int, list[HighlightItem]],
        summary: str,
    ) -> None:
        """Load the pane with relevant pages for one PDF."""
        self.pdf_path = pdf_path
        self.page_details = page_details
        self.page_highlights = page_highlights
        self.available_pages = pages
        self.summary_var.set(summary)
        if pages:
            self._show_page(pages[0])
        else:
            self._clear_preview("No relevant pages found.")

    def _show_page(self, page_number: int) -> None:
        if fitz is None:
            self._clear_preview("PyMuPDF is not installed. I need it to render previews.")
            return
        if not self.pdf_path:
            self._clear_preview("No PDF selected.")
            return

        self.current_page_number = page_number
        # PyMuPDF uses zero-based page indexes, while the rest of the app shows
        # human-friendly one-based page numbers.
        document = fitz.open(self.pdf_path)
        try:
            page = document.load_page(page_number - 1)
            zoom_x = 1.25
            zoom_y = 1.25
            matrix = fitz.Matrix(zoom_x, zoom_y)
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            page_height = float(page.rect.height)
            self._page_image = tk.PhotoImage(data=pixmap.tobytes("ppm"))
        finally:
            document.close()

        self.preview_canvas.delete("all")
        self.preview_canvas.configure(
            width=self._page_image.width(),
            height=self._page_image.height(),
        )
        self.preview_canvas.create_image(0, 0, anchor="nw", image=self._page_image)
        self._draw_highlights(page_number, zoom_x, zoom_y, page_height)
        self._set_details(self.page_details.get(page_number, []))

    def _draw_highlights(
        self,
        page_number: int,
        scale_x: float,
        scale_y: float,
        page_height: float,
    ) -> None:
        """Draw highlight rectangles over the rendered page image."""
        self._rendered_highlights = []
        for highlight in self.page_highlights.get(page_number, []):
            x0, y0, x1, y1 = highlight.rect
            # PDF rectangles use a bottom-left origin. Tkinter canvas coordinates
            # use a top-left origin, so y values must be flipped before drawing.
            top = (page_height - y1) * scale_y
            bottom = (page_height - y0) * scale_y
            fill = self.highlight_fill if highlight.selected else ""
            outline = self.highlight_outline if highlight.selected else "#94a3b8"
            width = 2 if highlight.selected else 1
            stipple = "gray12" if highlight.selected else ""
            self.preview_canvas.create_rectangle(
                x0 * scale_x,
                top,
                x1 * scale_x,
                bottom,
                fill=fill,
                outline=outline,
                width=width,
                dash=() if highlight.selected else (4, 3),
                stipple=stipple,
            )
            self._rendered_highlights.append(
                (
                    int(x0 * scale_x),
                    int(top),
                    int(x1 * scale_x),
                    int(bottom),
                    highlight.candidate_id,
                )
            )

    def _set_details(self, lines: list[str]) -> None:
        self.details.configure(state="normal")
        self.details.delete("1.0", tk.END)
        self.details.insert("1.0", "\n".join(lines) if lines else "No details for this page.")
        self.details.configure(state="disabled")

    def _clear_preview(self, message: str) -> None:
        self._page_image = None
        self.current_page_number = None
        self._rendered_highlights = []
        self.preview_canvas.delete("all")
        self.preview_canvas.create_text(
            20,
            20,
            anchor="nw",
            text=message,
            fill="#374151",
            font=("Segoe UI", 10),
        )
        self._set_details([message])

    def show_page(self, page_number: int) -> None:
        """Public wrapper so the app can sync page-driven UI state."""
        if self.available_pages and page_number not in self.available_pages:
            self._clear_preview("No relevant information on this page.")
            return
        self._show_page(page_number)

    def _on_canvas_double_click(self, event: tk.Event[tk.Canvas]) -> None:
        """Toggle the candidate whose source highlight was double-clicked."""
        if self.on_highlight_double_click is None:
            return

        for x0, y0, x1, y1, candidate_id in reversed(self._rendered_highlights):
            if candidate_id is None:
                continue
            # Later rectangles are checked first so the visible topmost highlight
            # wins when boxes overlap.
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.on_highlight_double_click(candidate_id)
                return


class PdfPreviewApp(tk.Tk):
    """Display source and target previews side by side."""

    def __init__(self) -> None:
        super().__init__()
        self.title("PDF Form Migration Preview")
        self.geometry("1400x900")

        self.source_path = tk.StringVar(value="data/source.pdf")
        self.target_path = tk.StringVar(value="data/target.pdf")
        self.output_path = tk.StringVar(value="data/test_write.pdf")
        self.plan: SectionAwareWritePlan | None = None
        self.selected_candidate_ids: set[str] = set()
        self.candidate_lookup: dict[str, WriteCandidateItem] = {}
        self.tree_item_to_candidate_id: dict[str, str] = {}
        self.current_source_page: int | None = None
        self.current_output_pdf: str | None = None
        self.shared_pages: list[int] = []
        self.output_preview_dirty = False

        # These state containers are refreshed after analysis and after each
        # selection change. They keep the UI, preview highlights, and writer input
        # pointing at the same candidate objects.
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        controls = ttk.Frame(self, padding=12)
        controls.grid(row=0, column=0, sticky="we")
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(4, weight=1)

        ttk.Label(controls, text="Source PDF").grid(row=0, column=0, sticky="w")
        ttk.Entry(controls, textvariable=self.source_path).grid(
            row=0, column=1, sticky="we", padx=(8, 8)
        )
        ttk.Button(controls, text="Browse", command=self._browse_source).grid(
            row=0, column=2, sticky="w"
        )

        ttk.Label(controls, text="Target PDF").grid(
            row=0, column=3, sticky="w", padx=(16, 0)
        )
        ttk.Entry(controls, textvariable=self.target_path).grid(
            row=0, column=4, sticky="we", padx=(8, 8)
        )
        ttk.Button(controls, text="Browse", command=self._browse_target).grid(
            row=0, column=5, sticky="w"
        )

        ttk.Label(controls, text="Output PDF").grid(
            row=1, column=0, sticky="w", pady=(10, 0)
        )
        ttk.Entry(controls, textvariable=self.output_path).grid(
            row=1, column=1, columnspan=4, sticky="we", padx=(8, 8), pady=(10, 0)
        )
        ttk.Button(controls, text="Analyze PDFs", command=self.analyze_plan).grid(
            row=1, column=5, sticky="e", padx=(16, 8), pady=(10, 0)
        )

        preview_row = ttk.Frame(self, padding=(12, 0, 12, 12))
        preview_row.grid(row=1, column=0, sticky="nsew")
        preview_row.columnconfigure(0, weight=1)
        preview_row.columnconfigure(1, weight=0)
        preview_row.columnconfigure(2, weight=1)
        preview_row.rowconfigure(0, weight=1)

        self.source_pane = PdfPreviewPane(
            preview_row,
            "Source PDF",
            highlight_fill="#bbf7d0",
            highlight_outline="#16a34a",
            on_highlight_double_click=self._toggle_candidate,
        )
        self.source_pane.grid(row=0, column=0, sticky="nsew")

        page_sync = ttk.LabelFrame(preview_row, text="Shared Pages", padding=12)
        page_sync.grid(row=0, column=1, sticky="ns", padx=12)
        page_sync.columnconfigure(0, weight=1)
        page_sync.rowconfigure(1, weight=1)

        ttk.Label(
            page_sync,
            text="Relevant pages",
            foreground="#374151",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        page_list_frame = ttk.Frame(page_sync)
        page_list_frame.grid(row=1, column=0, sticky="ns")
        page_list_frame.columnconfigure(0, weight=1)
        page_list_frame.rowconfigure(0, weight=1)

        self.shared_page_list = tk.Listbox(
            page_list_frame,
            exportselection=False,
            height=8,
            activestyle="none",
            width=12,
        )
        self.shared_page_list.grid(row=0, column=0, sticky="ns")
        self.shared_page_list.bind("<<ListboxSelect>>", self._handle_shared_page_selected)

        self.generate_output_button = ttk.Button(
            page_sync,
            text="Generate Output",
            command=self.generate_output_from_selection,
            padding=(18, 12),
        )
        self.generate_output_button.grid(row=2, column=0, sticky="ew", pady=(12, 6))

        self.generate_hint_var = tk.StringVar(
            value="Generate the output PDF after you change highlighted selections."
        )
        ttk.Label(
            page_sync,
            textvariable=self.generate_hint_var,
            foreground="#4b5563",
            wraplength=170,
            justify="left",
        ).grid(row=3, column=0, sticky="w")

        self.target_pane = PdfPreviewPane(
            preview_row,
            "Output PDF",
            highlight_fill="#bfdbfe",
            highlight_outline="#2563eb",
        )
        self.target_pane.grid(row=0, column=2, sticky="nsew")

        self.status_var = tk.StringVar(
            value="I am ready to preview the relevant source and target pages."
        )
        ttk.Label(
            self,
            textvariable=self.status_var,
            padding=(12, 0, 12, 12),
            foreground="#374151",
        ).grid(row=2, column=0, sticky="we")

    def _browse_source(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose source PDF",
            filetypes=[("PDF files", "*.pdf")],
        )
        if path:
            self.source_path.set(path)

    def _browse_target(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose target PDF",
            filetypes=[("PDF files", "*.pdf")],
        )
        if path:
            self.target_path.set(path)

    def analyze_plan(self) -> None:
        """Analyze the PDFs and show candidate write items before output generation."""
        try:
            source_pdf = self.source_path.get().strip()
            target_pdf = self.target_path.get().strip()
            output_pdf = self.output_path.get().strip()
            if not source_pdf or not target_pdf or not output_pdf:
                raise ValueError("I need the source PDF, target PDF, and output PDF paths.")

            # Analysis builds reviewable candidates only; it does not write an
            # output file until the learner clicks Generate Output.
            self.plan = build_section_aware_write_plan(source_pdf, target_pdf)
            self._load_candidate_tree(self.plan.candidate_items)
            self.output_preview_dirty = True
            self._refresh_generate_output_state()
            self.status_var.set(
                f"I analyzed {len(self.plan.candidate_items)} source values. "
                "Review the candidate list, then generate the output PDF."
            )
        except Exception as exc:  # pragma: no cover
            messagebox.showerror("Preview Error", str(exc))
            self.status_var.set(f"I could not analyze the PDFs: {exc}")

    def generate_output_from_selection(self) -> None:
        """Write only the selected candidate items and refresh both previews."""
        try:
            source_pdf = self.source_path.get().strip()
            target_pdf = self.target_path.get().strip()
            output_pdf = self.output_path.get().strip()
            if not source_pdf or not target_pdf or not output_pdf:
                raise ValueError("I need the source PDF, target PDF, and output PDF paths.")

            if self.plan is None:
                self.plan = build_section_aware_write_plan(source_pdf, target_pdf)
                self._load_candidate_tree(self.plan.candidate_items)

            # Convert the currently selected candidate IDs into the dictionary
            # format expected by the PDF writer.
            write_values, written_items = build_write_values_from_candidates(
                self.plan.candidate_items,
                self.selected_candidate_ids,
            )
            write_test_fields(target_pdf, output_pdf, write_values)
            self.current_output_pdf = output_pdf
            self.output_preview_dirty = False
            self._refresh_generate_output_state()
            self._populate_panes(source_pdf, output_pdf, self.plan, written_items)
            self.status_var.set(
                f"I wrote {len(written_items)} selected values into {Path(output_pdf).name}."
            )
        except Exception as exc:  # pragma: no cover
            messagebox.showerror("Preview Error", str(exc))
            self.status_var.set(f"I could not generate the selected output: {exc}")

    def _populate_panes(
        self,
        source_pdf: str,
        output_pdf: str,
        plan: SectionAwareWritePlan,
        written_items: list[SectionAwareWriteItem],
    ) -> None:
        source_details: dict[int, list[str]] = {}
        source_records_by_page: dict[int, list[object]] = {}
        # Group records by page so the text panel beside each preview mirrors the
        # rendered page currently on screen.
        for record in plan.source_records:
            source_records_by_page.setdefault(record.page_number, []).append(record)
        for page_number, records in source_records_by_page.items():
            max_name_width = max(len(record.full_name) for record in records)
            source_details[page_number] = [
                f"{record.full_name.ljust(max_name_width + 4)}= {record.value}"
                for record in records
            ]
        source_highlights = self._build_source_highlights(plan)

        target_details, target_highlights, written_target_pages = self._build_target_preview_state(
            plan,
            written_items,
        )

        source_summary = (
            f"I found {len(plan.source_records)} source values across "
            f"{len(plan.source_relevant_pages)} relevant pages."
        )
        target_summary = (
            f"I wrote {len(written_items)} selected values into "
            f"{Path(output_pdf).name} across {len(written_target_pages)} relevant pages."
        )

        self.source_pane.set_document(
            source_pdf,
            plan.source_relevant_pages,
            source_details,
            source_highlights,
            source_summary,
        )
        self.target_pane.set_document(
            output_pdf,
            written_target_pages,
            target_details,
            target_highlights,
            target_summary,
        )
        self._refresh_shared_pages(plan)
        self._refresh_candidate_tree()

    def select_all_ready_candidates(self) -> None:
        """Select every candidate that is safe to write by default."""
        if self.plan is None:
            return
        self.selected_candidate_ids = {
            item.item_id for item in self.plan.candidate_items if item.status == "ready"
        }
        self.output_preview_dirty = True
        self._refresh_generate_output_state()
        self._refresh_candidate_tree()
        self._refresh_source_highlights()
        self._refresh_target_preview()

    def clear_candidate_selection(self) -> None:
        """Clear all currently selected candidate items."""
        self.selected_candidate_ids.clear()
        self.output_preview_dirty = True
        self._refresh_generate_output_state()
        self._refresh_candidate_tree()
        self._refresh_source_highlights()
        self._refresh_target_preview()

    def _load_candidate_tree(self, candidate_items: list[WriteCandidateItem]) -> None:
        """Load candidate items into the app's internal selection state."""
        self.candidate_lookup = {item.item_id: item for item in candidate_items}
        self.tree_item_to_candidate_id = {}
        self.selected_candidate_ids = {
            item.item_id for item in candidate_items if item.selected_by_default
        }
        self.shared_pages = sorted({item.source_page_number for item in candidate_items})
        if self.current_source_page is None and self.shared_pages:
            self.current_source_page = self.shared_pages[0]
        self._refresh_candidate_tree()

    def _refresh_candidate_tree(self) -> None:
        """Refresh internal page-filtered candidate state."""
        self.tree_item_to_candidate_id = {}

    def _find_candidate_for_source_record(
        self,
        source_full_name: str,
    ) -> WriteCandidateItem | None:
        """Find the candidate associated with a source field path."""
        for item in self.candidate_lookup.values():
            if item.source_full_name == source_full_name:
                return item
        return None

    def _refresh_source_highlights(self) -> None:
        """Redraw the current source page so highlight selection stays in sync."""
        if self.current_source_page is None or self.plan is None or not self.source_pane.pdf_path:
            return
        self.source_pane.page_highlights = self._build_source_highlights(self.plan)
        self.source_pane.show_page(self.current_source_page)

    def _refresh_target_preview(self) -> None:
        """Refresh output highlights and details to reflect current selection."""
        if self.plan is None or not self.current_output_pdf:
            return

        _, written_items = build_write_values_from_candidates(
            self.plan.candidate_items,
            self.selected_candidate_ids,
        )
        target_details, target_highlights, written_target_pages = self._build_target_preview_state(
            self.plan,
            written_items,
        )
        current_target_page = self.target_pane.current_page_number
        target_summary = (
            f"Preview shows {len(written_items)} selected values in "
            f"{Path(self.current_output_pdf).name} across {len(written_target_pages)} relevant pages."
        )
        self.target_pane.set_document(
            self.current_output_pdf,
            written_target_pages,
            target_details,
            target_highlights,
            target_summary,
        )
        self._refresh_shared_pages(self.plan, preferred_page=current_target_page)

    def _build_target_preview_state(
        self,
        plan: SectionAwareWritePlan,
        written_items: list[SectionAwareWriteItem],
    ) -> tuple[dict[int, list[str]], dict[int, list[HighlightItem]], list[int]]:
        """Build target details and highlight overlays for the current selection."""
        target_details: dict[int, list[str]] = {}
        target_highlights: dict[int, list[HighlightItem]] = {}
        written_lookup = {item.target_name: item.value for item in written_items}
        written_target_names = {item.target_name for item in written_items}
        written_target_pages = sorted({item.target_page_number for item in written_items})
        target_records_by_page: dict[int, list[tuple[str, str]]] = {}

        # Walk target fields, not written items, so preview rectangles come from
        # the actual target PDF geometry.
        for field in plan.target_fields:
            if (
                field.full_name not in written_target_names
                and field.name not in written_target_names
            ):
                continue

            value = written_lookup.get(field.full_name) or written_lookup.get(field.name)
            target_records_by_page.setdefault(field.page_number, []).append(
                (field.full_name, value or "<missing>")
            )
            if field.rect is not None:
                target_highlights.setdefault(field.page_number, []).append(
                    HighlightItem(field.rect, field.name)
                )

        for page_number, records in target_records_by_page.items():
            max_name_width = max(len(full_name) for full_name, _ in records)
            target_details[page_number] = [
                f"{full_name.ljust(max_name_width + 4)}write -> {value}"
                for full_name, value in records
            ]

        return target_details, target_highlights, written_target_pages

    def _build_source_highlights(
        self,
        plan: SectionAwareWritePlan,
    ) -> dict[int, list[HighlightItem]]:
        """Build source highlight rectangles for all ready items on the page."""
        ready_candidate_lookup = {
            item.item_id: item for item in plan.candidate_items if item.status == "ready"
        }
        source_highlights: dict[int, list[HighlightItem]] = {}
        for record in plan.source_records:
            candidate = self._find_candidate_for_source_record(record.full_name)
            if record.rect is None or candidate is None:
                continue
            if candidate.item_id not in ready_candidate_lookup:
                continue
            # The selected flag controls whether a source highlight is solid
            # green or dashed gray after the learner toggles it.
            source_highlights.setdefault(record.page_number, []).append(
                HighlightItem(
                    record.rect,
                    record.name,
                    candidate.item_id,
                    selected=candidate.item_id in self.selected_candidate_ids,
                )
            )
        return source_highlights

    def _toggle_candidate(self, candidate_id: str) -> None:
        """Toggle one ready candidate item in or out of the write set."""
        candidate = self.candidate_lookup[candidate_id]
        if candidate.status != "ready":
            return
        if candidate_id in self.selected_candidate_ids:
            self.selected_candidate_ids.remove(candidate_id)
        else:
            self.selected_candidate_ids.add(candidate_id)
        self.output_preview_dirty = True
        self._refresh_generate_output_state()
        self._refresh_candidate_tree()
        self._refresh_source_highlights()
        self._refresh_target_preview()

    def _refresh_generate_output_state(self) -> None:
        """Update the center action copy based on whether output needs regenerating."""
        if self.output_preview_dirty:
            self.generate_output_button.configure(text="Generate Updated Output")
            self.generate_hint_var.set(
                "Selections changed. Generate the output PDF to save the updated result."
            )
            return

        self.generate_output_button.configure(text="Generate Output")
        self.generate_hint_var.set(
            "The generated output PDF matches the current highlighted selections."
        )

    def _refresh_shared_pages(
        self,
        plan: SectionAwareWritePlan,
        preferred_page: int | None = None,
    ) -> None:
        """Refresh the shared page list and sync both previews."""
        pages = sorted({item.source_page_number for item in plan.candidate_items})
        self.shared_pages = pages
        self.shared_page_list.delete(0, tk.END)
        for page in pages:
            self.shared_page_list.insert(tk.END, f"Page {page}")

        # Keep the user's current page when possible; otherwise fall back to the
        # first relevant page so both panes always show a meaningful preview.
        chosen_page = preferred_page if preferred_page in pages else self.current_source_page
        if chosen_page not in pages:
            chosen_page = pages[0] if pages else None

        self.current_source_page = chosen_page
        if chosen_page is None:
            return

        selected_index = pages.index(chosen_page)
        self.shared_page_list.selection_clear(0, tk.END)
        self.shared_page_list.selection_set(selected_index)
        self.shared_page_list.activate(selected_index)
        self.shared_page_list.see(selected_index)
        self.source_pane.show_page(chosen_page)
        self.target_pane.show_page(chosen_page)

    def _handle_shared_page_selected(self, event: tk.Event[tk.Listbox]) -> None:
        """Move both previews to the chosen shared page."""
        selection = event.widget.curselection()
        if not selection:
            return
        label = event.widget.get(selection[0])
        page_number = int(label.replace("Page ", ""))
        self.current_source_page = page_number
        self.source_pane.show_page(page_number)
        self.target_pane.show_page(page_number)
        self._refresh_candidate_tree()


def run() -> None:
    """Launch the Tkinter preview app."""
    app = PdfPreviewApp()
    app.analyze_plan()
    app.generate_output_from_selection()
    app.mainloop()
