"""Read a page: its text layer when it has one, OCR when it is only a picture.

Both readers return the same thing: lines of text, top to bottom, each with a confidence. Words far
apart on the same line (table columns, a label and its value) are joined by two spaces, so later
steps can still tell the columns apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pdfplumber
import pypdfium2 as pdfium

COLUMN_GAP = 12.0  # points: a wider gap between two words starts a new column
OCR_DPI = 200


@dataclass(frozen=True)
class Line:
    """One line of the page, and how sure the reader is about it (1.0 for a text layer)."""

    text: str
    confidence: float
    top: float  # 0 = top of the page, 1 = bottom


@dataclass(frozen=True)
class Page:
    """What a reader got from one page."""

    method: Literal["text layer", "ocr"]
    lines: list[Line]

    @property
    def text(self) -> str:
        """The whole page as plain text, one line per line."""
        return "\n".join(line.text for line in self.lines)


def _join(segments: list[tuple[float, float, str]]) -> str:
    """Segments of one line as (left, right, text): one space between words, two between columns."""
    out, last_right = "", None
    for left, right, text in sorted(segments):
        if last_right is not None:
            out += "  " if left - last_right > COLUMN_GAP else " "
        out, last_right = out + text, right
    return out


def text_layer(path: Path) -> Page:
    """The words a PDF stores, grouped into lines by their position. Exact, but only for typed PDFs."""
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        words = page.extract_words()
        height = float(page.height)
    rows: dict[int, list[tuple[float, float, str]]] = {}
    for word in words:
        rows.setdefault(round(float(word["top"])), []).append((float(word["x0"]), float(word["x1"]), word["text"]))
    lines = [Line(_join(segs), 1.0, top / height) for top, segs in sorted(rows.items())]
    return Page("text layer", lines)


@lru_cache(maxsize=1)
def ocr_engine() -> Any:  # noqa: ANN401 - rapidocr has no type hints
    """The OCR model, loaded once (about half a second). Its files ship inside the package."""
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def ocr_image(image: np.ndarray) -> list[Line]:
    """OCR one picture. RapidOCR finds text boxes; boxes at the same height become one line."""
    result, _ = ocr_engine()(image)
    height = image.shape[0]
    boxes = []
    for box, text, score in result or []:
        ys, xs = [p[1] for p in box], [p[0] for p in box]
        boxes.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), max(xs), text, float(score)))
    lines: list[list[tuple]] = []
    for box in sorted(boxes):
        if lines and abs(box[0] - lines[-1][0][0]) < lines[-1][0][1] / 2:
            lines[-1].append(box)
        else:
            lines.append([box])
    scale = 72 / OCR_DPI  # pixels -> points, so COLUMN_GAP means the same for both readers
    return [
        Line(
            _join([(b[2] * scale, b[3] * scale, b[4]) for b in row]),
            min(b[5] for b in row),
            row[0][0] / height,
        )
        for row in lines
    ]


def page_image(path: Path) -> np.ndarray:
    """The first page of a PDF as an RGB picture, for OCR."""
    page = pdfium.PdfDocument(path)[0]
    return np.asarray(page.render(scale=OCR_DPI / 72).to_pil().convert("RGB"))


@lru_cache(maxsize=64)
def _ocr_file(path: Path, _modified: int) -> tuple[Line, ...]:
    """OCR is the slow step (about a second a page): remember it per file and version."""
    return tuple(ocr_image(page_image(path)))


def read(path: Path, force_ocr: bool = False) -> Page:
    """Use the text layer if the PDF has one (exact and free); otherwise OCR a picture of the page."""
    if not force_ocr:
        page = text_layer(path)
        if page.lines:
            return page
    return Page("ocr", list(_ocr_file(path, path.stat().st_mtime_ns)))
