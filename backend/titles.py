"""
titles.py
---------
Builds a short, readable conversation title from the first complaint.

This is deliberately rule-based: it costs no Gemini quota and cannot invent
details that the user did not write.
"""

import re

MAX_TITLE_CHARS = 56

# Conversational openings that add nothing to a title.
_LEADING_PHRASES = (
    r"(hi|hello|hey|dear (sir|madam|team))[\s,!.]*",
    r"(sir|madam)[\s,!.]+",
    r"i (have )?(recently )?(purchased|bought|ordered|booked|paid for|subscribed to|availed)\s+",
    r"i (want|would like|wish) to (complain|file a complaint) (about|against|regarding)\s+",
    r"i (have|had|am having|got|received|saw)\s+",
    r"(an?|the|my)\s+",
)

# Words that make an awkward final word once the title is cut.
_TRAILING_WORDS = {
    "a", "an", "the", "and", "or", "but", "of", "for", "from", "to", "in", "on",
    "at", "with", "by", "is", "was", "it", "that", "which", "i", "my", "after",
}


def make_title(complaint: str) -> str:
    text = " ".join(complaint.split())

    # Strip openings repeatedly: "Hello, I bought a ..." -> "..."
    changed = True
    while changed:
        changed = False
        for pattern in _LEADING_PHRASES:
            stripped = re.sub(rf"^{pattern}", "", text, count=1, flags=re.IGNORECASE)
            if stripped and stripped != text:
                text, changed = stripped, True

    # First sentence only. A period between digits (e.g. 25.000) is not a break.
    first = re.split(r"(?<!\d)[.!?](?:\s|$)|(?<=\d)[.!?]\s", text, maxsplit=1)[0].strip()
    text = first if len(first) >= 8 else text

    truncated = len(text) > MAX_TITLE_CHARS
    if truncated:
        text = text[: MAX_TITLE_CHARS + 1].rsplit(" ", 1)[0][:MAX_TITLE_CHARS]
        words = text.split()
        while len(words) > 1 and words[-1].lower().strip(",;:") in _TRAILING_WORDS:
            words.pop()
        text = " ".join(words)

    text = text.rstrip(" ,;:-.!?")
    if not text:
        return "Consumer complaint"
    text = text[0].upper() + text[1:]
    return text + ("…" if truncated else "")
