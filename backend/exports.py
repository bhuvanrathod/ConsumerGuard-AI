"""
exports.py
----------
Turns an edited complaint draft into a downloadable file (text, Word or PDF).
Nothing is written to disk.
"""

import io
import re
from html import escape

import pymupdf
from docx import Document
from docx.shared import Mm, Pt

FILE_STEM = "consumer-complaint-draft"

# Characters that XML (and therefore .docx) cannot hold.
_INVALID_XML = re.compile(r"[^\t\n\r\x20-퟿-�\U00010000-\U0010FFFF]")


def _plain(text: str) -> str:
    """Normalise line endings and drop Markdown bold markers left by the model."""
    text = _INVALID_XML.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    return re.sub(r"\*\*(.+?)\*\*", r"\1", text)


def to_txt(text: str) -> bytes:
    # The byte-order mark makes Windows Notepad read the file as UTF-8.
    return _plain(text).replace("\n", "\r\n").encode("utf-8-sig")


def to_docx(text: str) -> bytes:
    document = Document()
    section = document.sections[0]
    section.page_height, section.page_width = Mm(297), Mm(210)
    section.left_margin = section.right_margin = Mm(22)
    section.top_margin = section.bottom_margin = Mm(20)
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for line in _plain(text).split("\n"):
        paragraph = document.add_paragraph(line)
        paragraph.paragraph_format.space_after = Pt(2)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def to_pdf(text: str) -> bytes:
    markup = (
        '<div style="font-family: sans-serif; font-size: 11pt; line-height: 1.45; '
        f'white-space: pre-wrap">{escape(_plain(text))}</div>'
    )
    story = pymupdf.Story(html=markup)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    page = pymupdf.paper_rect("a4")
    more = 1
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(page + (62, 57, -62, -57))
        story.draw(device)
        writer.end_page()
    writer.close()
    # Keep only the glyphs used, which makes the file much smaller.
    with pymupdf.open(stream=buffer.getvalue(), filetype="pdf") as document:
        document.subset_fonts()
        return document.tobytes(garbage=3, deflate=True)


FORMATS = {
    "txt": (to_txt, "text/plain; charset=utf-8"),
    "docx": (to_docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "pdf": (to_pdf, "application/pdf"),
}


def export(text: str, file_format: str) -> tuple[bytes, str, str]:
    """Return (content, media type, file name)."""
    build, media_type = FORMATS[file_format]
    return build(text), media_type, f"{FILE_STEM}.{file_format}"
