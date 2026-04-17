# Progress Log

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

## 2026-04-16

### Day 2 Summary

- I tested whether the filled personal data in `data/source.pdf` was stored in the XFA packets.
- The `datasets` XFA packet contained the field structure and many section names, but the personal fields I cared about were empty there.
- I then inspected other storage layers in the PDF and found that the real user-entered values were stored in widget annotation `/V` values.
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

- The XFA `datasets` packet exposed the field names and section layout, but not the filled personal values I was looking for in this sample PDF.
- The `extract_xfa_fields(...)` method has been commented out rather than deleted so I can revisit it later if a different XFA file actually stores useful data there.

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
