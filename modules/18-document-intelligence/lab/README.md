# crm-docs (module 18 lab)

Order forms and invoices, typed or scanned, become validated CRM data, with a confidence per field
and a person in the loop. See the [module README](../README.md).

```bash
make setup
make documents         # the 12 golden documents as PDFs, in output/documents/
make compare DOC=D01   # one page: text layer vs OCR
make extract DOC=D05   # fields, confidence, and why a field goes to review
make review            # confirm or fix the review queue
make eval              # per-field accuracy, calibration and the quality gate
make check             # no key, no network: rules, a fake LLM and the bundled OCR model
```
