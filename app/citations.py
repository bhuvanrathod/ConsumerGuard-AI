"""
citations.py
------------
Adds page and section locations to retrieved passages, and checks the section
numbers an answer cites against the evidence that was actually retrieved.

Locations are worked out from the files in data/raw/ at query time, so the
existing ChromaDB collection does not need to be re-ingested. Nothing is
guessed: if a passage cannot be placed unambiguously, the field stays None.

  page     PDF page (1 = first page of the file) on which the passage starts.
  section  Section / rule / regulation / paragraph number(s) covering the
           passage, taken from an unbroken 1, 2, 3 ... run of headings.
"""

import os
import re
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.environ.get("CONSUMERGUARD_RAW_DIR") or PROJECT_ROOT / "data" / "raw")

# Cosine distance above which even the closest passage is only loosely related.
# Measured on this knowledge base: real complaints score about 0.45-0.65, so this
# only catches clearly unrelated text. Some off-topic questions score lower and
# are left to the model's instructions.
WEAK_DISTANCE = 0.75

# A heading is "N." at the start of a line, followed (possibly on the next line)
# by English text. This skips the Hindi half of Gazette PDFs.
_HEADING = re.compile(
    r'^[ \t]*(\d{1,3})\.\s*(?=\(1\)\s*[A-Z"“]|[A-Z"“])', re.MULTILINE
)
_MIN_HEADINGS = 3


def _label_for(filename: str) -> Optional[str]:
    """Heading type for a document, or None when numbering cannot be trusted."""
    name = filename.lower()
    if "amendment" in name or "corrigendum" in name:
        return None  # they quote other documents' numbering
    if "regulation" in name:
        return "Regulation"
    if "rules" in name:
        return "Rule"
    if "guideline" in name:
        return "Paragraph"
    if re.search(r"(^|_)act(_|\.)", name):
        return "Section"
    return None


def _heading_chain(text: str) -> list[tuple[int, int]]:
    """Longest run of headings numbered 1, 2, 3 ... as [(offset, number), ...]."""
    candidates = [(m.start(), int(m.group(1))) for m in _HEADING.finditer(text)]
    best: list[tuple[int, int]] = []
    for index, (_, number) in enumerate(candidates):
        if number != 1:
            continue
        chain = [candidates[index]]
        for candidate in candidates[index + 1:]:
            if candidate[1] == chain[-1][1] + 1:
                chain.append(candidate)
        if len(chain) > len(best):
            best = chain
    return best if len(best) >= _MIN_HEADINGS else []


@lru_cache(maxsize=64)
def _index(filename: str) -> Optional[tuple]:
    """(full text, page start offsets, heading chain, label) for one document."""
    path = RAW_DIR / Path(filename).name
    if not path.is_file():
        return None
    if path.suffix.lower() == ".pdf":
        import pymupdf

        with pymupdf.open(str(path)) as document:
            pages = [page.get_text() for page in document]
        starts, offset = [], 0
        for page in pages:
            starts.append(offset)
            offset += len(page) + 1  # pages are joined with "\n", as in ingest.py
        text = "\n".join(pages)
    else:
        text, starts = path.read_text(encoding="utf-8", errors="replace"), []

    label = _label_for(path.name)
    return text, starts, _heading_chain(text) if label else [], label


def clear_cache() -> None:
    _index.cache_clear()


def locate(filename: str, passage: str) -> dict:
    """Return {"page", "section", "section_label"} for a retrieved passage."""
    result = {"page": None, "section": None, "section_label": None}
    try:
        index = _index(filename)
    except Exception:  # an unreadable file only costs the location
        return result
    if not index or not passage:
        return result
    text, starts, headings, label = index

    start = text.find(passage)
    if start < 0 or text.find(passage, start + 1) >= 0:
        return result  # missing or repeated: location would be a guess
    end = start + len(passage)

    if starts:
        result["page"] = bisect_right(starts, start)

    if headings:
        offsets = [offset for offset, _ in headings]
        current = bisect_right(offsets, start) - 1
        numbers = [number for offset, number in headings if start < offset < end]
        if current >= 0:
            numbers.insert(0, headings[current][1])
        if numbers:
            first, last = numbers[0], numbers[-1]
            result["section"] = str(first) if first == last else f"{first}–{last}"
            result["section_label"] = label
    return result


# ---------------------------------------------------------------------------
# Citation check
# ---------------------------------------------------------------------------

_REFERENCE = re.compile(
    r"\b(Section|Sec\.|Rule|Regulation|Paragraph)s?\s+"
    r"(\d{1,3})(?!\d)((?:\s?\(\s?[0-9A-Za-z]{1,5}\s?\))*)",
    re.IGNORECASE,
)


def _covers(section_range: str, number: int) -> bool:
    bounds = [int(part) for part in re.findall(r"\d+", section_range or "")]
    return bool(bounds) and bounds[0] <= number <= bounds[-1]


def unverified_references(
    answer: str,
    evidence: Iterable[str],
    sections: Iterable[tuple] = (),
) -> list[str]:
    """
    References in `answer` that cannot be found in the retrieved evidence.

    evidence : passage texts retrieved for this answer and earlier ones
    sections : (label, section-range) pairs detected for those passages

    A match shows the number appears in the evidence; it does not prove the
    answer describes that provision correctly.
    """
    combined = "\n".join(evidence)
    sections = list(sections)
    missing: list[str] = []
    for match in _REFERENCE.finditer(answer):
        word = match.group(1).lower().rstrip(".")
        label = "Section" if word == "sec" else word.capitalize()
        number = int(match.group(2))
        subparts = re.sub(r"\s", "", match.group(3))

        found = any(lbl == label and _covers(rng, number) for lbl, rng in sections) or bool(
            re.search(rf"\b{label}s?\s+{number}(?!\d)", combined, re.IGNORECASE)
            or re.search(rf'^[ \t]*{number}\.\s*[(A-Z"“]', combined, re.MULTILINE)
        )
        if found and subparts:
            first = subparts[: subparts.index(")") + 1]
            found = first in re.sub(r"\(\s+|\s+\)", lambda m: m.group().strip(), combined)

        reference = f"{label} {number}{subparts}"
        if not found and reference not in missing:
            missing.append(reference)
    return missing
