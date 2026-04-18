"""Tkinter preview UI for source and target PDFs."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .matcher import SectionAwareWritePlan, build_section_aware_write_plan
from .writer import build_page_coverage_report
from .writer import write_test_fields

try:
    import fitz
except ImportError:  # pragma: no cover
    fitz = None


HighlightItem = tuple[tuple[float, float, float, float], str]


class PdfPreviewPane(ttk.Frame):
    """Show relevant pages and a rendered PDF page preview."""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        highlight_fill: str,
        highlight_outline: str,
    ) -> None:
        super().__init__(master, padding=12)
        self.title = title
        self.pdf_path: str | None = None
        self.page_details: dict[int, list[str]] = {}
        self.page_highlights: dict[int, list[HighlightItem]] = {}
        self._page_image: tk.PhotoImage | None = None
        self.highlight_fill = highlight_fill
        self.highlight_outline = highlight_outline

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.rowconfigure(3, weight=1)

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

        page_frame = ttk.Frame(self)
        page_frame.grid(row=2, column=0, sticky="nsew")
        page_frame.columnconfigure(1, weight=1)
        page_frame.rowconfigure(0, weight=1)

        self.page_list = tk.Listbox(page_frame, exportselection=False, height=8)
        self.page_list.grid(row=0, column=0, sticky="nsw")
        self.page_list.bind("<<ListboxSelect>>", self._on_page_selected)

        preview_frame = ttk.Frame(page_frame)
        preview_frame.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        preview_frame.columnconfigure(0, weight=1)
        preview_frame.rowconfigure(0, weight=1)

        self.preview_canvas = tk.Canvas(
            preview_frame,
            background="#f8fafc",
            highlightthickness=0,
        )
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")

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
        self.summary_var.set(summary)
        self.page_list.delete(0, tk.END)

        for page_number in pages:
            self.page_list.insert(tk.END, f"Page {page_number}")

        if pages:
            self.page_list.selection_clear(0, tk.END)
            self.page_list.selection_set(0)
            self.page_list.activate(0)
            self._show_page(pages[0])
        else:
            self._clear_preview("No relevant pages found.")

    def _on_page_selected(self, event: tk.Event[tk.Listbox]) -> None:
        selection = event.widget.curselection()
        if not selection:
            return
        label = event.widget.get(selection[0])
        page_number = int(label.replace("Page ", ""))
        self._show_page(page_number)

    def _show_page(self, page_number: int) -> None:
        if fitz is None:
            self._clear_preview("PyMuPDF is not installed. I need it to render previews.")
            return
        if not self.pdf_path:
            self._clear_preview("No PDF selected.")
            return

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
        for rect, label in self.page_highlights.get(page_number, []):
            x0, y0, x1, y1 = rect
            top = (page_height - y1) * scale_y
            bottom = (page_height - y0) * scale_y
            self.preview_canvas.create_rectangle(
                x0 * scale_x,
                top,
                x1 * scale_x,
                bottom,
                fill=self.highlight_fill,
                outline=self.highlight_outline,
                width=2,
                stipple="gray12",
            )

    def _set_details(self, lines: list[str]) -> None:
        self.details.configure(state="normal")
        self.details.delete("1.0", tk.END)
        self.details.insert("1.0", "\n".join(lines) if lines else "No details for this page.")
        self.details.configure(state="disabled")

    def _clear_preview(self, message: str) -> None:
        self._page_image = None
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
        ttk.Button(controls, text="Load Preview", command=self.load_preview).grid(
            row=1, column=6, sticky="e", padx=(16, 0), pady=(10, 0)
        )

        paned = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        paned.grid(row=1, column=0, sticky="nsew")

        self.source_pane = PdfPreviewPane(
            paned,
            "Source PDF",
            highlight_fill="#bbf7d0",
            highlight_outline="#16a34a",
        )
        self.target_pane = PdfPreviewPane(
            paned,
            "Output PDF",
            highlight_fill="#bfdbfe",
            highlight_outline="#2563eb",
        )
        paned.add(self.source_pane, weight=1)
        paned.add(self.target_pane, weight=1)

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

    def load_preview(self) -> None:
        """Build the preview plan and populate both panes."""
        try:
            source_pdf = self.source_path.get().strip()
            target_pdf = self.target_path.get().strip()
            output_pdf = self.output_path.get().strip()
            if not source_pdf or not target_pdf or not output_pdf:
                raise ValueError("I need the source PDF, target PDF, and output PDF paths.")

            self.plan = build_section_aware_write_plan(source_pdf, target_pdf)
            write_test_fields(target_pdf, output_pdf, self.plan.write_values)
            self._populate_panes(source_pdf, output_pdf, self.plan)
            self.status_var.set(
                f"I found {len(self.plan.source_relevant_pages)} relevant source pages and "
                f"{len(self.plan.written_target_pages)} relevant output pages."
            )
        except Exception as exc:  # pragma: no cover
            messagebox.showerror("Preview Error", str(exc))
            self.status_var.set(f"I could not load the preview: {exc}")

    def _populate_panes(
        self,
        source_pdf: str,
        output_pdf: str,
        plan: SectionAwareWritePlan,
    ) -> None:
        source_details: dict[int, list[str]] = {}
        source_highlights: dict[int, list[HighlightItem]] = {}
        source_records_by_page: dict[int, list[object]] = {}
        for record in plan.source_records:
            source_records_by_page.setdefault(record.page_number, []).append(record)
            if record.rect is not None:
                source_highlights.setdefault(record.page_number, []).append(
                    (record.rect, record.name)
                )
        for page_number, records in source_records_by_page.items():
            max_name_width = max(len(record.full_name) for record in records)
            source_details[page_number] = [
                f"{record.full_name.ljust(max_name_width + 4)}= {record.value}"
                for record in records
            ]

        target_details: dict[int, list[str]] = {}
        target_highlights: dict[int, list[HighlightItem]] = {}
        written_lookup = {item.target_name: item.value for item in plan.written_items}
        written_target_names = {item.target_name for item in plan.written_items}
        target_records_by_page: dict[int, list[tuple[str, str]]] = {}
        for field in plan.target_fields:
            if field.full_name not in written_target_names and field.name not in written_target_names:
                continue

            value = written_lookup.get(field.full_name) or written_lookup.get(field.name)
            target_records_by_page.setdefault(field.page_number, []).append(
                (field.full_name, value or "<missing>")
            )
            if field.rect is not None:
                target_highlights.setdefault(field.page_number, []).append(
                    (field.rect, field.name)
                )
        for page_number, records in target_records_by_page.items():
            max_name_width = max(len(full_name) for full_name, _ in records)
            target_details[page_number] = [
                f"{full_name.ljust(max_name_width + 4)}write -> {value}"
                for full_name, value in records
            ]

        source_summary = (
            f"I found {len(plan.source_records)} source values across "
            f"{len(plan.source_relevant_pages)} relevant pages."
        )
        target_summary = (
            f"I wrote {len(plan.written_items)} mapped values into "
            f"{Path(output_pdf).name} across {len(plan.written_target_pages)} relevant pages."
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
            plan.written_target_pages,
            target_details,
            target_highlights,
            target_summary,
        )


def run() -> None:
    """Launch the Tkinter preview app."""
    app = PdfPreviewApp()
    app.load_preview()
    app.mainloop()
