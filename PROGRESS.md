# Progress Log

## 2026-04-20

### Summary

- Day-four work focused on turning the Tkinter preview into a more user-facing selection workflow.
- Candidate write items are now built in the matching layer so the UI can track selectable source-to-target writes without exposing low-level dictionaries.
- The desktop flow now separates `Analyze PDFs` from `Generate Output`, so preview and write steps are more explicit.
- The preview now uses one shared page list in the center column to move both source and output panes together.
- Source-field selection is now driven directly from the PDF preview: double-clicking a source highlight toggles whether that value should be written.
- The output preview now updates live with the current selection state, while `Generate Output` remains the explicit save-to-file step.
- Deselected source fields are still shown with a lighter dashed outline so users can recover from a misclick and re-select them.
- The field-selection table that existed during the first pass was removed from the visible UI to keep the interface simpler and less technical.

### Function: `build_write_values_from_candidates(candidate_items, selected_item_ids=None)`

File: `src/matcher.py`

```text
[Candidate write items]
   |
   v
[Keep only status == ready]
   |
   v
[Apply selected item ids if provided]
   |
   v
[Choose target key: full-name match or unique short-name match]
   |
   v
[Return write_values + written_items]
```

How to test:

```bash
python -c "from src.matcher import build_section_aware_write_plan, build_write_values_from_candidates; plan=build_section_aware_write_plan('data/source.pdf','data/target.pdf'); print(len(plan.candidate_items)); print(len(build_write_values_from_candidates(plan.candidate_items)[0]))"
```

What to check:

- The plan should expose candidate write items with selection metadata
- The built `write_values` payload should only contain `ready` items
- The helper should support filtering down to a chosen subset of candidate ids

### Function: `PdfPreviewApp.generate_output_from_selection()`

File: `src/ui_app.py`

```text
[Analyze PDFs]
   |
   v
[Build section-aware write plan]
   |
   v
[User toggles source highlights]
   |
   v
[Live source/output preview refresh]
   |
   v
[Generate Output]
   |
   v
[Write selected values to output PDF]
```

How to test:

```bash
python ui.py
```

What to check:

- The UI should start from `data/source.pdf` and `data/target.pdf`
- The center column should list only relevant shared pages
- Clicking a shared page should move both previews to the same page number
- Double-clicking a green source highlight should deselect it and remove the corresponding output highlight
- Double-clicking a faint dashed source outline should re-select it
- The output preview should update immediately as selection changes
- The center `Generate Output` button should save the currently selected result to `data/test_write.pdf`

Current day-four UI state:

- The left pane shows source pages and source-field highlights
- The middle column shows relevant shared pages plus the main output-generation action
- The right pane shows the current output preview based on selected fields
- Source selection is performed directly on the PDF preview instead of in a separate field table

## 2026-04-17

### Summary

- Day-three work focused on target inspection, section-aware writing, and a preview-oriented desktop UI.
- `data/target.pdf` was confirmed to expose a large AcroForm field inventory that can be inspected with `pypdf`.
- The target template was confirmed to contain personal-information fields such as `BCSurname[0]`, `BCGivenName[0]`, `DOB[0]`, `POB[0]`, `country[0]`, `centimeters[0]`, and `eyeColour[0]`.
- Section-aware matching was added so duplicate target widgets such as home and mailing address fields can be treated separately.
- A Tkinter preview UI was added to show relevant source pages on the left and generated output pages on the right.

### Function: `list_target_fields(pdf_path)`

File: `src/writer.py`

```text
Target PDF
   |
   v
[Open AcroForm With PdfReader]
   |
   v
[Walk Each Page /Annots Array]
   |
   v
[Keep Widgets With /T]
   |
   v
[Return name + page + field type + rect]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --list-target-fields --target-filter BCSurname
python main.py data/source.pdf data/target.pdf --list-target-fields --target-filter section4
```

What to check:

- The output should include page numbers and rectangles for matching fields
- `BCSurname[0]` should be reported on page `2`

### Function: `write_test_fields(template_path, output_path, values)`

File: `src/writer.py`

```text
Blank Target PDF
   |
   v
[Clone Document Into PdfWriter]
   |
   v
[Set NeedAppearances]
   |
   v
[Update Matching Form Field Values]
   |
   v
[Write New Output PDF]
   |
   v
[Read Back Widget /V For Verification]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --test-write-field BCSurname[0] --test-write-value DAY3_TEST
```

What to check:

- The command should create `data/test_write.pdf`
- The CLI should print the matched page and rectangle for the chosen field
- The CLI should read back `BCSurname[0] = DAY3_TEST` from the output PDF

### Function: `build_source_target_match_report(source_field_names, target_field_names)`

File: `src/writer.py`

```text
Filled Source Widget Names
   |
   v
[Collect Target Widget Names]
   |
   v
[Exact Name Intersection]
   |
   +----> [Matched Names]
   |
   +----> [Source-Only Names]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --check-source-target-match
```

What to check:

- The output should report how many filled source fields exist
- The output should list matched field names
- Unmatched count should be `0` for the current sample pair if exact-name overlap holds

<!--
### Function: `make_test_label(field_name)`

File: `src/writer.py`

```text
Source Field Name
   |
   v
[Remove [index] suffix when present]
   |
   v
[Return simple test label]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --test-write-source-matches
```

What to check:

- The command should create `data/test_write_source_matches.pdf`
- Each matched target field should contain its simple source field label instead of real personal data
- Read-back verification should report labels like `BCSurname`, `DOB`, `address`, and `confirmEmail`
-->

### Function: `build_page_coverage_report(matched_field_names, target_fields)`

File: `src/writer.py`

```text
Matched Field Names
   |
   v
[Scan Target Widget Inventory]
   |
   v
[Keep Matched Widgets Only]
   |
   v
[Group By Page Number]
   |
   v
[Return Page Coverage Report]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --page-coverage-report
```

What to check:

- The output should group matched fields under page headers
- Each line should show the field name, field type, and widget rectangle
- This should make it easy to verify where all 15 source-matched fields land in the target PDF

### Function: `build_section_aware_write_plan(source_pdf, target_pdf)`

File: `src/matcher.py`

```text
Source Widget Records
   |
   v
[Target Widget Inventory]
   |
   v
[Section-Aware Match Plan]
   |
   +----> [Relevant Source Pages]
   |
   +----> [Relevant Target Pages]
   |
   +----> [Write Values]
```

How to test:

```bash
python -c "from src.matcher import build_section_aware_write_plan; plan=build_section_aware_write_plan('data/source.pdf','data/target.pdf'); print(plan.source_relevant_pages, plan.target_relevant_pages)"
```

What to check:

- The source relevant pages should include the pages that contain extracted user-entered values
- The target relevant pages should include the pages that contain matched destination fields

### Function: `--fill-matched-source-values`

File: `main.py`

```text
Source PDF Widget Values
   |
   v
[Exact Match Against Target Field Names]
   |
   v
[Build field -> real source value mapping]
   |
   v
[Write Into Target PDF]
   |
   v
[Save As data/test_write.pdf]
   |
   v
[Read Back Written Values]
```

How to test:

```bash
python main.py data/source.pdf data/target.pdf --fill-matched-source-values
```

What to check:

- The command should create or refresh `data/test_write.pdf`
- The output should report the written unambiguous values
- The output should print a skipped duplicated target fields report
- Read-back verification should show the real source values only for the safely written fields

### Function: `ui.py`

File: `ui.py`, `src/ui_app.py`

```text
Source PDF Path        Target PDF Path
      |                      |
      v                      v
[Build Section-Aware Match Plan]
      |                      |
      v                      v
[Render Relevant Source Pages]   [Write Output PDF]
      |                      |
      v                      v
[Show Source Preview]       [Render Relevant Output Pages]
      |                      |
      +-------- Split-Pane Tkinter Preview --------+
```

How to test:

```bash
python ui.py
```

What to check:

- The window should show a left source pane and a right output pane
- Each pane should list only the relevant pages
- Selecting a page should show the rendered PDF page and its field details

## 2026-04-16

### Summary

- Day-two testing focused on whether the filled personal data in `data/source.pdf` was stored in the XFA packets.
- The `datasets` XFA packet contained the field structure and many section names, but the personal fields needed for the sample were empty there.
- Other storage layers in the PDF were then inspected, and the real user-entered values were found in widget annotation `/V` values.
- This means the source PDF is XFA-based in structure, but for this sample file the useful filled data is coming from the widget annotation layer rather than the XFA dataset layer.
- Verified examples found in widget values include surname, given name, date of birth, place of birth, country of birth, height, eye colour, email, phone number, and address details.
- Based on that finding, `extract_xfa_fields(...)` has been commented out for now, and the working extraction path is `extract_widget_fields(...)`.

### Function: `extract_xfa_fields(pdf_path)`

File: `src/extractor.py`

```text
PDF File
   |
   v
[Find /XFA Packet Array]
   |
   v
[Read Referenced Stream Objects]
   |
   v
[FlateDecode / Decompress]
   |
   v
[Load datasets XML]
   |
   v
[Flatten Non-Empty Leaf Values]
   |
   v
[Return dict[path -> value]]
```

How to test:

```bash
python src/extractor.py data/source.pdf --show-packets
python main.py data/source.pdf data/target.pdf --extract-only
```

What to check:

- The output should report `type=xfa` for `data/source.pdf`
- The XFA packets list should include `datasets`
- The extractor should print non-empty values such as page counters and filled XFA values
- `--include-empty --limit 50` should preview the first 50 leaf fields, including blank ones

Key finding:

- The XFA `datasets` packet exposed the field names and section layout, but not the filled personal values needed for this sample PDF.
- The `extract_xfa_fields(...)` method has been commented out rather than deleted so it can be revisited later if a different XFA file actually stores useful data there.

### Function: `extract_widget_fields(pdf_path)`

File: `src/extractor.py`

```text
PDF File
   |
   v
[Scan PDF Objects]
   |
   v
[Keep /Subtype /Widget Objects With /V]
   |
   v
[Decode /T, /TU, /NM, /V Literal Strings]
   |
   v
[Return dict[field -> value]]
```

How to test:

```bash
python src/extractor.py data/source.pdf --source widgets --limit 20
python main.py data/source.pdf data/target.pdf --extract-only --source widgets --limit 20
```

What to check:

- The output should include filled values like surname, given name, date of birth, place of birth, country, height, and eye colour

Key finding:

- Widget annotation `/V` values contained the filled personal data that was not present in the XFA `datasets` packet.

## 2026-04-14

### Function: `detect_pdf_type(pdf_path)`

File: `src/detector.py`

```text
PDF File
   |
   v
[Read PDF Bytes]
   |
   v
[Check /XFA]
   |
   +---- yes ----> [Return "xfa"]
   |
   +---- no ----->
                  [Check /AcroForm or /Fields]
                           |
                           +---- yes ----> [Return "acroform"]
                           |
                           +---- no -----> [Return "static"]
```

How to test:

(With both PDF files in data folder)
```bash
python src/detector.py
```

Expected result:

```text
data/source.pdf: type=xfa, fillable=yes
data/target.pdf: type=acroform, fillable=yes
```

### Function: `is_fillable_pdf(pdf_path)`

File: `src/detector.py`

```text
[detect_pdf_type(pdf_path)]
   |
   v
[Is type "xfa" or "acroform"?]
   |
   +---- yes ----> [Return True]
   |
   +---- no -----> [Return False]
```

How to test:

```bash
python src/detector.py data/source.pdf data/target.pdf
```

What to check:

- If the type is `xfa` or `acroform`, the output should show `fillable=yes`
- If the type is `static`, the output should show `fillable=no`
