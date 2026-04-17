# PDF Form Migration Engine

`pdf-form-migration-engine` is a local data migration tool designed to transfer structured form data between versioned PDF templates.

It is positioned as a system, not a one-off script: a reusable pipeline for detecting PDF format, extracting structured data, mapping fields between template versions, validating values, and producing standardized output documents.

Supports extraction from XFA and AcroForm PDFs and outputs standardized AcroForm PDFs.

## Project Overview

The purpose of this project is to reduce manual re-entry when PDF form versions change while keeping the migration process deterministic, traceable, and contributor-friendly.

At a high level, the system is intended to:

- support both XFA and AcroForm input PDFs
- automatically detect PDF type before processing
- extract structured values from supported source documents
- map old fields to a new schema
- standardize and validate data
- convert heterogeneous inputs into standardized AcroForm output
- run locally through a CLI-based workflow

## Scope

### In Scope

- Source PDFs: XFA and AcroForm
- Target PDFs: AcroForm only
- Local execution through a CLI-based tool

### Out of Scope (MVP)

- Static or flattened PDFs
- OCR-based extraction
- Cloud deployment

## Architecture

```text
PDF Input
   |
   v
[PDF Type Detection]
   |
   v
+-----------------+------------------+
| AcroForm        | XFA              |
| Extraction      | XML Extraction   |
+-----------------+------------------+
   |
   v
[Field Mapping]
   |
   v
[Validation & Transformation]
   |
   v
[AcroForm Writer]
```

## Features

- Supports both XFA and AcroForm input PDFs
- Automatic PDF type detection
- Converts heterogeneous inputs into standardized AcroForm output
- Local execution with a CLI-first workflow
- Structured field mapping between old and new form versions
- Validation and transformation before write-back

## MVP Scope

The initial release is considered complete when milestones `M1` through `M7` are finished.

**MVP input**

- Source PDF containing customer data
- Target AcroForm PDF template

**MVP output**

- Populated AcroForm PDF
- Processing summary log

**MVP capabilities**

- PDF type detection
- XFA and AcroForm source handling
- Rule-based schema mapping
- Data cleaning and validation
- Deterministic end-to-end pipeline

## Assumptions

- Target PDFs follow the AcroForm standard
- Source PDFs contain structured data in XFA or AcroForm format
- Field mappings can be resolved through configuration

## Limitations

- XFA support depends on accessible embedded XML
- Static PDFs are not supported
- UI (Tkinter) is not included in the current version

## Current Extraction Note

### Day 2 - Source Data Location

**Goal**  
Confirm where the useful filled values are actually stored inside `data/source.pdf`.

**What I tested**

- I checked the XFA packet layer, especially the `datasets` packet
- I checked the PDF widget annotation layer for stored `/V` values
- I compared both layers against the visible personal information in the form

**What I found**

- The XFA `datasets` packet exposed the field structure and section layout
- The personal values I needed were not stored in the XFA `datasets` packet for this sample
- The filled personal values were stored in widget annotation `/V` entries instead

**Examples found in widget values**

- `BCSurname[0] = CHEN`
- `BCGivenName[0] = ALEX`
- `DOB[0] = 1990-01-02`
- `POB[0] = Shanghai`
- `centimeters[0] = 175`
- `eyeColour[0] = Brown`

**Current code status**

- `extract_xfa_fields(...)` in `src/extractor.py` has been commented out for now
- `extract_xfa_packets(...)` is still kept for packet inspection such as `--show-packets`
- The active CLI extraction path currently relies on widget-value extraction

## Roadmap

Priority labels used in this roadmap:

- `MUST` - required for the MVP
- `SHOULD` - important post-MVP improvements
- `NICE` / `ADVANCED` - optional future enhancements

### M1 - Project Setup and Sample Data `[MUST]`

**Goal**  
Create a reproducible environment and prepare test artifacts.

**Deliverables**

- Repository scaffold: `src/`, `tests/`, `data/`, `configs/`
- 2-3 sample PDFs, including old filled forms and a new blank template
- Dependency setup with `Poetry` or `requirements.txt`
- Basic CLI entry point in `main.py`

**Done when**

- `python main.py --help` runs successfully
- Sample PDFs load without errors

### M2 - PDF Type Detection `[MUST]`

**Goal**  
Route files to the correct processing path based on PDF type.

**Deliverables**

- `detect_pdf_type(pdf_path) -> {acroform|xfa|static}`
- Logs showing the detected type

**Done when**

- Known sample PDFs are classified correctly

### M3 - Field Extraction (AcroForm) `[MUST]`

**Goal**  
Extract field-value pairs reliably from AcroForm PDFs.

**Deliverables**

- `extract_fields(pdf_path) -> dict`
- Field inventory report including field name, value, and type

**Done when**

- At least 95% of fields are extracted correctly from sample AcroForm PDFs

### M4 - Mapping Engine (Rule-Based) `[MUST]`

**Goal**  
Map fields from the old schema to the new schema deterministically.

**Deliverables**

- `mapping.json` defining `old_field -> new_field`
- `apply_mapping(old_dict, mapping) -> new_dict`

**Done when**

- Core fields such as name, date of birth, and IDs map correctly end to end

### M5 - Data Standardization and Validation `[MUST]`

**Goal**  
Clean and validate data before writing it into the new template.

**Deliverables**

- Normalizers for trimming, proper case, and date formatting
- Validators for required fields, date logic, and enum checks
- Error and warning collection

**Done when**

- Invalid inputs are flagged clearly
- Cleaned outputs are consistent

### M6 - PDF Re-Population (Writer) `[MUST]`

**Goal**  
Fill the new PDF template with mapped and validated data.

**Deliverables**

- `fill_pdf(template_path, data_dict, out_path)`
- Field coverage report showing filled and missing fields

**Done when**

- The generated PDF opens successfully with correctly populated fields

### M7 - End-to-End Pipeline and Logging `[MUST]`

**Goal**  
Run the full migration workflow through a single command.

**Deliverables**

- Orchestrator: `run_pipeline(old_pdf, new_template)`
- `processing_summary.txt` containing counts, errors, and timings
- Structured logs with `INFO`, `WARN`, and `ERROR`

**Done when**

- One command reliably produces an output PDF and a processing summary

### M8 - Fuzzy Mapping for Schema Drift `[SHOULD]`

**Goal**  
Support renamed or slightly changed field names.

**Deliverables**

- Similarity matching using `difflib` or `rapidfuzz`
- Confidence score for each suggested mapping
- Manual override support through configuration

**Done when**

- Unseen field names can be auto-mapped with a tunable confidence threshold around `0.85`

### M9 - Mapping Preview Output `[SHOULD]`

**Goal**  
Make mapping results easy to review before writing the final PDF.

**Deliverables**

- CSV or console preview table with columns: `Old Field | New Field | Value | Confidence | Status`

**Done when**

- Users can review and verify mappings before the write step

### M10 - Simple UI (Streamlit) `[NICE]`

**Goal**  
Provide a lightweight, demo-friendly interface.

**Deliverables**

- Upload old and new PDFs
- Preview mappings
- Download processed output

**Done when**

- A non-technical user can run the migration flow from a simple UI

### M11 - XFA or OCR Fallback `[ADVANCED]`

**Goal**  
Expand support beyond standard AcroForm PDFs.

**Deliverables**

- XFA detection with graceful fallback handling
- Optional OCR pipeline using tools such as Tesseract or Textract

**Done when**

- Non-AcroForm inputs still produce partial extraction where possible

### M12 - Version Comparison (Diff) `[NICE]`

**Goal**  
Explain differences between old and new form versions.

**Deliverables**

- Report showing added, removed, and renamed fields

**Done when**

- Stakeholders can clearly understand schema changes between template versions

## Planned Project Structure

Planned modules for `src/`:

- `detector.py` - PDF type detection
- `extractor.py` - field extraction
- `mapper.py` - rule-based and fuzzy mapping
- `transformer.py` - data cleaning and validation
- `writer.py` - PDF writing and template population
- `pipeline.py` - end-to-end orchestration
- `utils/` - logging and configuration helpers

## Test Strategy

- Unit tests for mapping logic, validators, and normalizers
- Integration tests for the end-to-end flow on sample PDFs
- Edge-case tests for missing fields, invalid dates, and empty values

## Future Work

- Add a Tkinter-based UI for file upload and mapping visualization
- Extend support for static PDFs through OCR
- Improve XFA extraction robustness across vendor-specific templates

## Summary

This project is focused on building a dependable local migration system for versioned PDF forms. It accepts structured XFA and AcroForm inputs, standardizes processing through a detection layer and mapping pipeline, and produces AcroForm output suitable for downstream use.
