"""Write the golden documents as PDFs: typed ones with a text layer, scanned ones as a picture only.

Deterministic: the same golden file always gives the same bytes, so tests and results are stable.
A scan is the typed page rendered to an image, rotated, blurred and sprinkled with noise, then put
back into a PDF with no text layer: what a scanner or a phone app sends you.
"""

from __future__ import annotations

import io
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from fpdf import FPDF
from PIL import Image, ImageFilter

from crm_docs.documents import GoldenDocument

# noise (grey levels), blur radius (pixels), rotation (degrees)
SCANS = {"light": (14.0, 0.5, 0.8), "heavy": (34.0, 0.9, -1.8)}
SCAN_DPI = 150
FIXED_DATE = datetime(2026, 11, 30, tzinfo=UTC)  # PDFs store a creation date: fixed, for identical bytes


def money(value: float | Decimal) -> str:
    """1044 -> 'EUR 1,044.00'."""
    return f"EUR {Decimal(str(value)):,.2f}"


def long_date(value: date) -> str:
    """Order forms print dates the way people write them: '3 November 2026'."""
    return f"{value.day} {value:%B %Y}"


def _pdf() -> FPDF:
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED_DATE)
    pdf.set_margins(20, 20, 20)
    pdf.add_page()
    return pdf


def _header(pdf: FPDF, title: str) -> None:
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "ACME CLOUD", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 9, title, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 11)


def _field(pdf: FPDF, label: str, value: str) -> None:
    pdf.cell(45, 8, f"{label}:")
    pdf.cell(0, 8, value, new_x="LMARGIN", new_y="NEXT")


def _footer(pdf: FPDF) -> None:
    pdf.set_y(-30)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 5, "Acme Cloud S.L. - Calle Ficticia 1, 28001 Madrid - billing@acme-cloud.example")


def order_form_pdf(fields: dict) -> bytes:
    """A one-page order form."""
    pdf = _pdf()
    _header(pdf, "Order form")
    _field(pdf, "Customer ID", fields["customer_id"])
    _field(pdf, "Customer name", fields["customer_name"])
    _field(pdf, "Order date", long_date(fields["order_date"]))
    _field(pdf, "Plan", fields["plan"].capitalize())
    _field(pdf, "Seats", str(fields["seats"]))
    _field(pdf, "Discount", f"{fields['discount_pct']}%")
    _field(pdf, "Monthly total", money(fields["monthly_total"]))
    pdf.ln(10)
    pdf.set_font("Helvetica", "I", 10)
    pdf.multi_cell(0, 6, "Signed on behalf of the customer. Prices per seat and month, VAT not included.")
    _footer(pdf)
    return bytes(pdf.output())


def invoice_pdf(fields: dict) -> bytes:
    """A one-page invoice with a table of lines."""
    pdf = _pdf()
    _header(pdf, "Invoice")
    _field(pdf, "Invoice number", fields["invoice_number"])
    _field(pdf, "Customer ID", fields["customer_id"])
    _field(pdf, "Customer name", fields["customer_name"])
    _field(pdf, "Invoice date", fields["invoice_date"].isoformat())
    _field(pdf, "Due date", fields["due_date"].isoformat())
    pdf.ln(6)
    widths = (80, 20, 35, 35)
    pdf.set_font("Helvetica", "B", 11)
    for width, head in zip(widths, ("Description", "Qty", "Unit price", "Amount"), strict=True):
        pdf.cell(width, 8, head, border="B", align="L" if head == "Description" else "R")
    pdf.ln()
    pdf.set_font("Helvetica", "", 11)
    for line in fields["lines"]:
        row = (line["description"], str(line["quantity"]), money(line["unit_price"]), money(line["amount"]))
        for width, cell in zip(widths, row, strict=True):
            pdf.cell(width, 8, cell, align="L" if cell == row[0] else "R")
        pdf.ln()
    pdf.ln(4)
    for label, key in (("Subtotal", "subtotal"), ("VAT (21%)", "vat"), ("Total", "total")):
        pdf.cell(sum(widths[:3]), 8, f"{label}:", align="R")
        pdf.cell(widths[3], 8, money(fields[key]), align="R", new_x="LMARGIN", new_y="NEXT")
    _footer(pdf)
    return bytes(pdf.output())


def render(pdf_bytes: bytes, dpi: int = SCAN_DPI) -> Image.Image:
    """The first page of a PDF as a greyscale picture."""
    page = pdfium.PdfDocument(pdf_bytes)[0]
    return page.render(scale=dpi / 72).to_pil().convert("L")


def scan(pdf_bytes: bytes, quality: str, seed: int) -> bytes:
    """Print, then scan: a picture of the page with noise, blur and rotation, in a PDF with no text layer."""
    noise, blur, angle = SCANS[quality]
    image = render(pdf_bytes).rotate(angle, expand=False, fillcolor=255, resample=Image.Resampling.BICUBIC)
    pixels = np.asarray(image, dtype=np.float32)
    pixels += np.random.default_rng(seed).normal(0.0, noise, pixels.shape)
    image = Image.fromarray(pixels.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    pdf = FPDF(format="A4")
    pdf.set_creation_date(FIXED_DATE)
    pdf.add_page()
    pdf.image(buffer, x=0, y=0, w=pdf.w, h=pdf.h)
    return bytes(pdf.output())


def document_pdf(doc: GoldenDocument) -> bytes:
    """The PDF for one golden document, typed or scanned."""
    typed = order_form_pdf(doc.fields) if doc.type == "order_form" else invoice_pdf(doc.fields)
    return scan(typed, doc.scan, seed=int(doc.id[1:])) if doc.scan else typed


def generate(docs: list[GoldenDocument], out_dir: Path) -> list[Path]:
    """Write every document to out_dir/<id>.pdf. Returns the paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for doc in docs:
        path = out_dir / f"{doc.id}.pdf"
        path.write_bytes(document_pdf(doc))
        paths.append(path)
    return paths
