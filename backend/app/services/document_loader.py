import logging
from pathlib import Path
import re
from typing import Any

import pymupdf

from app.config import DOCUMENT_CATALOG

logger = logging.getLogger(__name__)


def _extract_doc_metadata(first_page_text: str) -> dict[str, str]:
    doc_code = ""
    effective_date = ""
    title = ""

    lines = [ln.strip() for ln in first_page_text.splitlines() if ln.strip()]
    if lines:
        title = lines[0]

    code_match = re.search(r"Document Code:\s*([A-Z0-9\-]+)", first_page_text)
    if code_match:
        doc_code = code_match.group(1).strip()

    date_match = re.search(r"Effective Date:\s*([^\n]+)", first_page_text)
    if date_match:
        effective_date = date_match.group(1).strip()

    return {
        "title": title,
        "doc_code": doc_code,
        "effective_date": effective_date,
    }


def load_pdf(pdf_path: Path) -> dict[str, Any]:
    """Reads a PDF with PyMuPDF and returns page records plus document metadata."""
    filename = pdf_path.name
    catalog_entry = DOCUMENT_CATALOG.get(
        filename,
        {"category": "general", "label": pdf_path.stem.replace("_", " ").title()},
    )

    doc = pymupdf.open(pdf_path)
    try:
        pages: list[dict[str, Any]] = []
        doc_meta: dict[str, str] = {"title": filename, "doc_code": "", "effective_date": ""}

        for idx, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            if idx == 1:
                doc_meta = _extract_doc_metadata(text)

            pages.append(
                {
                    "page": idx,
                    "text": text,
                }
            )

        logger.info("Loaded %s (%d pages, code=%s)", filename, len(pages), doc_meta["doc_code"])
        return {
            "source": filename,
            "path": str(pdf_path),
            "category": catalog_entry["category"],
            "category_label": catalog_entry["label"],
            "title": doc_meta["title"],
            "doc_code": doc_meta["doc_code"],
            "effective_date": doc_meta["effective_date"],
            "pages": pages,
        }
    finally:
        doc.close()


def load_all_pdfs(data_dir: Path) -> list[dict[str, Any]]:
    pdf_files = sorted(data_dir.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No PDF files found in {data_dir}")
    return [load_pdf(pdf_path) for pdf_path in pdf_files]
