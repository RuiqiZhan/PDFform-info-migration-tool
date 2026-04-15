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


