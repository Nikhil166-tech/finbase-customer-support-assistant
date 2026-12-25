import re
from typing import Tuple


# PyMuPDF extracts the Rupee glyph (₹) in these FinBase PDFs as ASCII 'I'
# immediately followed by a digit (e.g., I1,000, I50,00,000, I1.5L/mo).
_RUPEE_I_PATTERN = re.compile(r"\bI(?=\d)")
_BROKEN_GLYPH_PATTERN = re.compile(r"[■□\ufffd](?=\s*\d)")
_TOC_LINK_PATTERN = re.compile(
    r"^\s*[•\-*]?\s*\[Section[^\]]+\]\(#section-\d+\)\s*$", re.MULTILINE
)
_BOLD_PATTERN = re.compile(r"\*\*([^*]+)\*\*")
_INLINE_CODE_PATTERN = re.compile(r"`([^`]+)`")
_PAGE_NUMBER_PATTERN = re.compile(r"^\s*Page\s+\d+(?:\s+of\s+\d+)?\s*$", re.IGNORECASE)


def fix_currency_symbols(text: str) -> Tuple[str, int]:
    """Restores corrupted Rupee symbols while leaving numerical amounts untouched."""
    text, count_i = _RUPEE_I_PATTERN.subn("₹", text)
    text, count_box = _BROKEN_GLYPH_PATTERN.subn("₹", text)
    return text, count_i + count_box


def clean_page_text(raw_text: str) -> Tuple[str, dict[str, int]]:
    """Cleans PDF extraction artifacts without dropping headings, numbers, or tables."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    text, rupee_fixes = fix_currency_symbols(text)

    # Remove Table of Contents markdown anchor links
    text, toc_removed = _TOC_LINK_PATTERN.subn("", text)

    # Strip literal markdown formatting emitted inside the source PDFs
    text = _BOLD_PATTERN.sub(r"\1", text)
    text = _INLINE_CODE_PATTERN.sub(r"\1", text)

    cleaned_lines: list[str] = []
    for line in text.splitlines():
        normalized = re.sub(r"[ \t]+", " ", line).strip()
        if not normalized:
            continue
        if normalized.lower() == "table of contents":
            continue
        if _PAGE_NUMBER_PATTERN.match(normalized):
            continue
        cleaned_lines.append(normalized)

    cleaned = "\n".join(cleaned_lines)
    # Rejoin obvious broken line wraps only when a line ends mid-sentence and
    # the next line starts with a lowercase letter or continuation word.
    cleaned = re.sub(
        r"([a-z0-9,₹\)%])\n(?=[a-z\(])",
        r"\1 ",
        cleaned,
    )
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    stats = {
        "rupee_fixes": rupee_fixes,
        "toc_lines_removed": toc_removed,
    }
    return cleaned, stats
