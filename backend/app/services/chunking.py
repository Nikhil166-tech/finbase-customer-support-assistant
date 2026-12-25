import re
from typing import Any, Tuple

from app.services.preprocessing import clean_page_text

_SECTION_HEADER_RE = re.compile(
    r"^(Section\s+(?:\d+(?:\.\d+)?|[A-Z]+-EXT-\d+)\s*:\s*.+)$"
)
_FAQ_START_RE = re.compile(r"^(Q\d{3}\s*:\s*.+)$")
_POLICY_REF_RE = re.compile(
    r"\b((?:FB-[A-Z0-9]+-[A-Z0-9\-]+)|(?:[A-Z]{2,5}-(?:POL|SOP|RULE|REG|OPS|SEC|STD|MEC|CCO|WLTH)-\d+))\b"
)
_FAQ_NOISE_BULLET_RE = re.compile(
    r"^[•\-]\s*(?:Instrument Category|Risk-o-meter Rating|Tax implication|"
    r"Verification reference|Switch Route|Reconciliation code|"
    r"Dispute turnaround time|Tier Scope|Billing Engine Code|"
    r"Customer notification|Dispute window|Account Classification|"
    r"Verification engine|Statement proof|Support resolution SLA|"
    r"Applicability|Verification note|Exception criteria|Escalation SLA|"
    r"Verification Protocol|Security Event Log|Escalation Protocol|"
    r"Regulatory reporting window)\s*:",
    re.IGNORECASE,
)


def _fingerprint_text(text: str) -> str:
    """Normalizes section numbers and templated IDs to detect boilerplate repeats."""
    fp = text.lower()
    fp = re.sub(r"\b(?:section|clause|rule|standard|protocol|guideline)\s+\d+(?:\.\d+)?", "sec_n", fp)
    fp = re.sub(r"\b[a-z]{2,5}-[a-z]{2,5}-\d+\b", "code_n", fp)
    fp = re.sub(r"\bfb-[a-z0-9\-]+\b", "fb_code", fp)
    fp = re.sub(r"\d+", "n", fp)
    fp = re.sub(r"\s+", " ", fp).strip()
    return fp[:600]


def _normalize_faq_stem(question_line: str) -> str:
    stem = re.sub(r"^Q\d{3}\s*:\s*", "", question_line, flags=re.IGNORECASE)
    stem = re.sub(r"\([^)]*(?:case|query|inquiry)\s+\d+\)\s*$", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"\s+", " ", stem).strip().lower()
    return stem


def _split_long_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Splits narrative text cleanly on line/sentence boundaries with overlap."""
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    units = [u.strip() for u in re.split(r"(?<=\n)|(?<=\.\s)", text) if u.strip()]
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for unit in units:
        unit_len = len(unit)
        if current and current_len + unit_len + 1 > chunk_size:
            chunk = " ".join(current).strip()
            if chunk:
                chunks.append(chunk)

            # Carry trailing overlap units into the next chunk
            overlap_units: list[str] = []
            overlap_len = 0
            for prev in reversed(current):
                if overlap_len + len(prev) > chunk_overlap and overlap_units:
                    break
                overlap_units.insert(0, prev)
                overlap_len += len(prev) + 1
            current = overlap_units
            current_len = overlap_len

        current.append(unit)
        current_len += unit_len + 1

    if current:
        tail = " ".join(current).strip()
        if tail:
            chunks.append(tail)

    return chunks


def _extract_policy_ref(text: str, fallback: str = "") -> str:
    match = _POLICY_REF_RE.search(text)
    return match.group(1) if match else fallback


def _chunk_faq_section(
    doc: dict[str, Any],
    section_title: str,
    lines: list[Tuple[int, str]],
    seen_stems: set[str],
) -> Tuple[list[dict[str, Any]], int, int]:
    """Splits FAQ directory into one chunk per unique question stem."""
    entries: list[Tuple[int, list[str]]] = []
    cur_page = lines[0][0] if lines else 1
    cur_lines: list[str] = []

    for page, line in lines:
        if _FAQ_START_RE.match(line):
            if cur_lines:
                entries.append((cur_page, cur_lines))
            cur_page = page
            cur_lines = [line]
        else:
            if cur_lines:
                # Skip noisy synthetic telemetry bullets attached to every repeated FAQ
                if not _FAQ_NOISE_BULLET_RE.match(line):
                    cur_lines.append(line)

    if cur_lines:
        entries.append((cur_page, cur_lines))

    kept: list[dict[str, Any]] = []
    deduped = 0

    for page, entry_lines in entries:
        q_line = entry_lines[0]
        stem = _normalize_faq_stem(q_line)
        if stem in seen_stems:
            deduped += 1
            continue
        seen_stems.add(stem)

        # Strip synthetic trailing tag like "(Operational case 1)" from the question line
        clean_q = re.sub(
            r"\s*\([^)]*(?:case|query|inquiry)\s+\d+\)\s*$", "", q_line, flags=re.IGNORECASE
        ).strip()
        body = "\n".join([clean_q] + entry_lines[1:]).strip()
        if not body:
            continue

        policy_ref = _extract_policy_ref(body, doc.get("doc_code", ""))
        chunk_text = f"[{doc['category_label']} | {section_title}]\n{body}"
        kept.append(
            {
                "text": chunk_text,
                "metadata": {
                    "source": doc["source"],
                    "category": doc["category"],
                    "category_label": doc["category_label"],
                    "doc_code": doc.get("doc_code", ""),
                    "effective_date": doc.get("effective_date", ""),
                    "page": page,
                    "section": section_title,
                    "policy_ref": policy_ref,
                    "chunk_type": "faq",
                },
            }
        )

    return kept, len(entries), deduped


def chunk_document(
    doc: dict[str, Any],
    chunk_size: int = 750,
    chunk_overlap: int = 120,
) -> Tuple[list[dict[str, Any]], dict[str, int]]:
    """Builds section-aware, deduplicated chunks for one loaded PDF document."""
    stats = {
        "rupee_fixes": 0,
        "toc_lines_removed": 0,
        "raw_sections": 0,
        "deduped_sections": 0,
        "raw_faqs": 0,
        "deduped_faqs": 0,
    }

    # Flatten cleaned lines paired with their originating page number
    tagged_lines: list[Tuple[int, str]] = []
    for page_rec in doc["pages"]:
        cleaned, page_stats = clean_page_text(page_rec["text"])
        stats["rupee_fixes"] += page_stats["rupee_fixes"]
        stats["toc_lines_removed"] += page_stats["toc_lines_removed"]
        for line in cleaned.splitlines():
            line = line.strip()
            if line:
                tagged_lines.append((page_rec["page"], line))

    # Group lines into sections
    sections: list[Tuple[str, int, list[Tuple[int, str]]]] = []
    current_title = "Overview"
    current_page = 1
    current_lines: list[Tuple[int, str]] = []

    for page, line in tagged_lines:
        if _SECTION_HEADER_RE.match(line):
            if current_lines:
                sections.append((current_title, current_page, current_lines))
            current_title = line
            current_page = page
            current_lines = []
        else:
            current_lines.append((page, line))

    if current_lines:
        sections.append((current_title, current_page, current_lines))

    # Drop tiny page-1 header-only cover metadata from chunking (kept in doc metadata)
    chunks: list[dict[str, Any]] = []
    seen_section_fps: dict[str, int] = {}
    seen_faq_stems: set[str] = set()
    chunk_idx = 0

    for sec_title, sec_page, sec_lines in sections:
        if sec_title == "Overview" and sec_page == 1:
            continue

        stats["raw_sections"] += 1

        if "FAQ Directory" in sec_title:
            faq_chunks, raw_faqs, deduped_faqs = _chunk_faq_section(
                doc, sec_title, sec_lines, seen_faq_stems
            )
            stats["raw_faqs"] += raw_faqs
            stats["deduped_faqs"] += deduped_faqs
            for item in faq_chunks:
                chunk_idx += 1
                item["id"] = f"{doc['source'].replace('.pdf', '')}_c{chunk_idx:03d}"
                chunks.append(item)
            continue

        body_text = "\n".join(line for _, line in sec_lines).strip()
        if not body_text:
            continue

        fp = _fingerprint_text(body_text)
        if fp in seen_section_fps:
            # Collapse repeated templated operational sections into one canonical record
            stats["deduped_sections"] += 1
            canonical_idx = seen_section_fps[fp]
            existing_merged = chunks[canonical_idx]["metadata"].get("merged_note", "")
            short_name = sec_title.split(":")[0].strip()
            if not existing_merged:
                chunks[canonical_idx]["metadata"]["merged_note"] = f"Similar clauses collapsed: {short_name}"
            else:
                chunks[canonical_idx]["metadata"]["merged_note"] = f"{existing_merged}, {short_name}"
            continue

        # Keep table-heavy master schedules intact when reasonably compact
        is_schedule = any(
            kw in sec_title.lower()
            for kw in ("matrix", "schedule", "slab", "tenure", "exclusions", "grievance")
        )
        max_len = 1900 if is_schedule else chunk_size
        parts = _split_long_text(body_text, max_len, chunk_overlap)

        first_created_idx = len(chunks)
        policy_ref = _extract_policy_ref(body_text, doc.get("doc_code", ""))

        for part in parts:
            chunk_idx += 1
            chunk_text = f"[{doc['category_label']} | {sec_title}]\n{part}"
            chunks.append(
                {
                    "id": f"{doc['source'].replace('.pdf', '')}_c{chunk_idx:03d}",
                    "text": chunk_text,
                    "metadata": {
                        "source": doc["source"],
                        "category": doc["category"],
                        "category_label": doc["category_label"],
                        "doc_code": doc.get("doc_code", ""),
                        "effective_date": doc.get("effective_date", ""),
                        "page": sec_page,
                        "section": sec_title,
                        "policy_ref": policy_ref,
                        "chunk_type": "schedule" if is_schedule else "policy",
                    },
                }
            )

        if first_created_idx < len(chunks):
            seen_section_fps[fp] = first_created_idx

    return chunks, stats
