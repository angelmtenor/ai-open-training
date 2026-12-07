Below is the text of one $kind, read from a PDF. It may come from OCR: spaces can be missing
("CustomerID:C0754") and letters can be misread ("CO008" for "C0008").

Fill the JSON schema with what the document says. Rules:

- Copy values as printed, even when they look wrong (a total that does not add up, a date that does
  not make sense). Other checks run later: your job is to read, not to correct the document.
- Fix only what OCR broke: put the missing spaces back in names and descriptions, and read a
  customer ID as C followed by four digits.
- Dates as YYYY-MM-DD. Amounts as plain numbers, without currency or thousands separators.
- If a field is not on the page, or you cannot read it, use null. Never guess.

<document>
$text
</document>
