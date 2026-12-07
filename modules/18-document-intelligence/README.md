# 18 — Document intelligence with scripts

> **Goal:** turn order forms and invoices, typed or scanned, into validated CRM data, and know which
> fields a person must check.
>
> **Level 1 (AI with scripts) · Rung 1 (scripts) · ~4 h · Skills Map 1.2, 1.4, 2.2**
>
> **Optional.** Take it any time after [module 08](../08-evals-scripts/README.md): it uses module 05's
> LLM client and module 08's idea of a quality gate. The core path goes on with module 09.

## Why this matters

Module 06 turned documents into **answers**. Many real projects need documents turned into **data**:
an order form becomes a row in the CRM, an invoice becomes a payment to check. Some of those
documents are typed PDFs. Many are scans or phone photos.

Getting it right most of the time is easy. The hard part is knowing **which fields are wrong**. A
total read as 1,653 instead of 1,563 that goes straight into the CRM costs more than a person
checking ten fields by hand. So this module is as much about checks and confidence as about reading.

## Concepts

<p align="center"><img src="../../docs/img/figures/18-document-intelligence.svg" alt="Typed PDFs are read from their text layer and scanned ones with OCR; an extractor fills a schema; checks and a confidence per field send each field straight to the CRM or to a person, whose corrections become labelled data for the eval" width="100%"></p>

### Two kinds of PDF

A PDF is a container, and two documents with the same `.pdf` extension can be very different:

| | Typed PDF | Scanned PDF |
|---|---|---|
| What it stores | The words, with their position on the page (a **text layer**) | A picture of the page |
| How you read it | Ask the PDF for its words (`pdfplumber`) | **OCR**: a model finds the text in the picture |
| How exact | Exact | Mostly right, with a **confidence score** per line |

The lab checks the text layer first: it is exact and free. Only when it is empty does it run OCR.

### OCR and layout

OCR finds boxes of text and reads each one. This lab uses
[RapidOCR](https://github.com/RapidAI/RapidOCR): it runs on the CPU, and its models ship inside the
Python package, so nothing is downloaded. Its English is not perfect, and that is useful here: it
drops spaces (`CustomerID:C0754`), swaps letters (`CO008` for `C0008`, `lnvoice` for `Invoice`)
and sometimes misses a word. Real OCR does all of these.

**Layout** is where the text is. Boxes at the same height form a line, and a wide gap between two
boxes marks a new column. That is how a table row stays a row: `Enterprise plan seats  615  EUR 49.00`.

### Extraction into a schema

The target is a Pydantic model per document type, as in module 05:

```python
class OrderForm(BaseModel):
    customer_id: str | None = None
    order_date: date | None = None
    seats: int | None = None
    monthly_total: Decimal | None = None
    ...
```

Every field may be `None`: "I could not read it" is a real answer, and it is better than a guess.
Two extractors fill it:

- **Rules**: regular expressions and loose label matching. Free, instant and offline: the baseline.
- **An LLM**: the page text and a prompt ([`prompts/extract.md`](lab/prompts/extract.md)), with
  module 05's `ask_json`, which validates the JSON against the schema and retries once.

### Checks the model cannot make

Schema validation proves the **shape** is right: a date is a date. It cannot prove the **value** is
right. Business checks can ([`validate.py`](lab/src/crm_docs/validate.py)):

- the numbers add up: seats × price − discount, each invoice line, subtotal + VAT = total;
- the dates make sense: not in the future, due after issued;
- the customer exists in the CRM, under that name.

A failed check never throws the document away. It marks the field, and the field goes to a person.
Sometimes the reader made a mistake. Sometimes **the paper is wrong**: a customer added it up badly.
Both need a person.

### A confidence per field, and human review

Each field gets a confidence ([`confidence.py`](lab/src/crm_docs/confidence.py)):

| Situation | Confidence |
|---|---|
| Read from a text layer | 1.0 |
| Read with OCR | That line's OCR score, for example 0.94 |
| Not on the page as written (the model reformatted it, or made it up) | 0.5 |
| Failed a check | at most 0.4 |
| Not found | 0.0 |

Below a threshold (0.95 by default, `DOCS_REVIEW_BELOW`), the field goes to a **review queue**. A
person confirms it or types the right value, and the reviewed record is saved in the golden set's
format: every correction is a new labelled example.

### Per-field evaluation and calibration

The golden set ([`golden/documents.yaml`](lab/golden/documents.yaml)) holds 12 documents with what is
printed on each. The eval compares field by field, **exact match after normalising**: `Bluecrest
Motors` equals `BluecrestMotors`, and 1653 equals 1653.00.

Accuracy alone is not enough. **Calibration** asks whether the confidence means something:

- **straight-through accuracy**: of the fields nobody checks, how many are right? This is where
  errors cost money, so the gate wants at least 0.98.
- **errors caught**: of the wrong fields, how many went to a person?
- **straight-through rate**: how much work the pipeline saves. A pipeline that sends everything to
  review is always right and useless.

[`thresholds.yaml`](lab/thresholds.yaml) sets a minimum for each, like module 08's gate.

## Lab

```bash
cd ~/ai-open-training/modules/18-document-intelligence/lab
make setup          # about 500 MB: the OCR runtime and its models are inside the packages
```

Everything except `EXTRACTOR=llm` runs offline, with no API key.

### Step 1 — The documents

```bash
make documents
```

```text
output/documents/D01.pdf  order_form  typed
…
output/documents/D12.pdf  invoice     heavy
✓ 12 documents
```

Open `output/documents/D01.pdf` and `D12.pdf` side by side. D01 is a clean typed form. D12 looks like
a phone photo of a printed invoice: grey, blurred, slightly rotated. Read the comments at the top of
[`golden/documents.yaml`](lab/golden/documents.yaml): four documents are wrong on purpose.

### Step 2 — Read a page two ways

```bash
make compare DOC=D01
```

```text
TEXT LAYER                            OCR (confidence)
Customer ID:  C0754                   1.00  Customer ID:  C0754
Customer name:  Novabase Analytics    0.99  Customername:  NovabaseAnalytics
Order date:  3 November 2026          0.99  Order date:  3November2026
Monthly total:  EUR 1,044.00          0.99  Monthly total:  EUR 1,044.00
```

The same page, read from its text layer and with OCR on a picture of it. Even on a clean page, OCR
drops spaces. Now a real scan:

```bash
make read DOC=D04
```

```text
D04 · read with: ocr · 11 lines

0.98  CustomerID:  C0233
0.97  Customername:  BluecrestMotors
0.94  Order date:  10November2026
0.96  Monthly total:  EUR1,653.00
```

There is no text layer, so OCR is the only way in. Try `make read DOC=D12`: the rotated table splits
one row into two lines. Try `DOC=D10`: a quantity of 1 has disappeared.

### Step 3 — Extract with rules

```bash
make extract DOC=D04
```

```text
D04 · order form · read with ocr

  ok     0.98  customer_id     C0233
  ok     0.97  customer_name   Bluecrest Motors
  REVIEW 0.94  order_date      2026-11-10
                                · read with OCR confidence 0.94
  ok     0.99  seats           60
  ok     0.96  monthly_total   1653.00
```

Read [`rules.py`](lab/src/crm_docs/rules.py). Notice two tricks that make messy OCR usable:

- Labels are compared **loosely**, after removing spaces and case, with a similarity cutoff. That is
  how `lnvoicenumber:` still finds the invoice number.
- Values are **repaired with what the schema knows**: a customer ID is a C and four digits, so `CO008`
  becomes `C0008`. The CRM repairs names: `BluecrestMotors` matches Bluecrest Motors once squashed,
  so it takes the CRM's spelling.

### Step 4 — Checks send the right fields to a person

```bash
make extract DOC=D05
make extract DOC=D11
```

```text
  REVIEW 0.40  monthly_total   154.00
                                · read with OCR confidence 0.97
                                · check failed: 12 × 12 - 0% = 144.00
```

OCR read D05 well (0.97). The **paper** is wrong, and only the check could tell. In D11, look at the
customer ID: it was repaired from `CO008`, so the value is "not on the page as written" and gets 0.5.
A repair is a guess, and a guess gets checked.

### Step 5 — Review

```bash
make review
```

For each field below the threshold you see the value, its confidence and why. Press Enter to keep
it, or type the right value. For D06, type `C0754`: the CRM says Novabase Analytics is C0754, and the
paper says C9754. Invoice lines are typed as `description | qty | unit price | amount`, rows
separated by `;`.

Open `output/reviewed.yaml`. It is in the golden set's format: once you trust a correction, copy the
document into `golden/documents.yaml` and it is tested on every run from then on.

### Step 6 — Evaluate

```bash
make eval
```

```text
confidence   fields  accuracy
0.00–0.50         5      0.80
0.50–0.90         2      1.00
0.90–0.95        11      1.00
0.95–0.99        26      1.00
0.99–1.00        52      1.00

metric                      score
accuracy                    0.99
straight_through.rate       0.81
straight_through.accuracy   1.00
review.catches_errors       1.00

wrong fields: D10.lines (reviewed)
✓ quality gate passed
```

Read the calibration table from the bottom up: the high-confidence fields are all right, and the
only wrong field (D10's lost quantity) sat in the lowest bin and went to a person. That is what a
useful confidence looks like.

Now move the threshold and watch the trade-off:

```bash
DOCS_REVIEW_BELOW=0.9 make eval     # less work for people: does anything wrong slip through?
DOCS_REVIEW_BELOW=0.99 make eval    # safer: how much of the work is left for people?
```

### Step 7 — The LLM as extractor

Set up `.env` as in module 05 (a Claude key, or Ollama), then:

```bash
make extract DOC=D12 EXTRACTOR=llm
make eval EXTRACTOR=llm
```

With Ollama on a CPU, pick a model that does not think out loud. `qwen3:4b` reasons before every
answer: about 10 minutes per page. `qwen3:4b-instruct` answers directly, in about a minute and a
half per page, so the whole eval takes some 15 minutes:

```bash
ollama pull qwen3:4b-instruct
LLM_MODEL=qwen3:4b-instruct make eval EXTRACTOR=llm
```

On a test run it passed the gate with the same straight-through accuracy as the rules (1.00). It
also made a classic mistake: on D11 it put the Subtotal, VAT and Total rows inside the invoice's
table lines. The line check caught it ("a line is missing its quantity, unit price or amount"), so
the field went to a person instead of the CRM.

Compare with the rules. Where is the LLM better (names with their spaces back, a split table row)?
Where is it worse, or more expensive? The checks and the confidence do not change: a value the model
reformatted or invented is "not on the page as written", and a total that does not add up fails its
check, whoever extracted it.

### Step 8 — Tests

```bash
make check
```

The tests write the documents to a temporary folder, run the real OCR on the scans, and use a fake
LLM client for the LLM path. One test breaks the extractor on purpose (every seat count off by one)
with review switched off, and checks that **the gate fails**.

## Challenges

1. **A harder scan.** Add a document with `scan: heavy` and long customer names to the golden set.
   Which fields does OCR break, and do they all reach review?
2. **Cross-check the CRM.** Add a check that an order form's plan matches the customer's current plan
   in `subscriptions.csv`, or flags an upgrade. Is that a check, or a business rule for a person?
3. **A third document type.** Add a delivery note (schema, generator, rules, checks, three golden
   documents). How much of the pipeline did you reuse?
4. **Compare OCR engines.** Install Tesseract (`apt install tesseract-ocr`, then `pytesseract`) and
   read the same scans. Which one keeps the spaces? Which one has better calibrated scores?

## Done when…

- [ ] `make compare` shows the same page read from its text layer and with OCR, and you can say why they differ
- [ ] `make extract` sends D05, D06, D11 and D12 to review for the right reason
- [ ] You reviewed the queue and `output/reviewed.yaml` has your corrections
- [ ] `make eval` passes the gate, and you can read its calibration table
- [ ] `make check` is green

## Going further

- [pdfplumber](https://github.com/jsvine/pdfplumber): a PDF's words, lines and tables with positions
- [RapidOCR](https://github.com/RapidAI/RapidOCR) and [Tesseract](https://github.com/tesseract-ocr/tesseract): OCR on the CPU
- [Docling](https://github.com/docling-project/docling): layout, reading order and tables from many document formats, when a script is not enough
- [Anthropic: PDF support](https://platform.claude.com/docs/en/build-with-claude/pdf-support): sending the PDF itself to the model, pictures included
- [AI Open Platform](https://github.com/angelmtenor/ai-circus-framework)'s assisted forms: the same ideas (extraction, validation, a person in the loop) at full scale, behind a web app
