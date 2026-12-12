"""
components.py
-------------
Reusable interface pieces. All dynamic text placed inside HTML is escaped.
"""

import json
import re
from html import escape

import streamlit as st

from app.citations import WEAK_DISTANCE, unverified_references
from frontend.ui import icons, session

DISCLAIMER = (
    "ConsumerGuard AI provides educational legal information. It is not a substitute "
    "for professional legal advice, and an answer based on your description does not "
    "establish that any law has been broken."
)

# Section heading used by the model -> (display title, icon).
SECTIONS = {
    "Complaint Category": ("Complaint category", "list-checks"),
    "Summary of Your Situation": ("Summary of your situation", "file-text"),
    "Applicable Consumer Rights": ("Applicable consumer rights", "shield-check"),
    "Relevant Legal Provisions": ("Relevant legal provisions", "scale"),
    "Possible Violations": ("Possible violations", "triangle-alert"),
    "Recommended Actions": ("Recommended actions", "arrow-right"),
    "Evidence Checklist": ("Evidence checklist", "clipboard-list"),
    "Where to File a Complaint": ("Where to file a complaint", "landmark"),
    "Escalation Path": ("Where to file a complaint", "landmark"),
    "Complaint Draft": ("Complaint draft", "pencil"),
    "Important Disclaimer": ("Important disclaimer", "info"),
}
_HEADING = re.compile(r"^\s*#{1,4}\s*(?:\d+[.)]\s*)?\**(.+?)\**\s*:?\s*$")


# ---------------------------------------------------------------------------
# Small pieces
# ---------------------------------------------------------------------------

def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def safe_markdown(text: str) -> str:
    """Stop model or user text triggering LaTeX or loading remote images."""
    return text.replace("$", "\\$").replace("![", "[")


def plain_label(text: str) -> str:
    """Escape Markdown characters for use in a widget label."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|>~$<:])", r"\\\1", " ".join(text.split()))


def brand() -> None:
    html(
        '<div class="cg-brand">'
        f'<span class="cg-mark">{icons.svg("shield-check", 20, "#FFFFFF")}</span>'
        '<span><div class="cg-brand-name">ConsumerGuard AI</div>'
        '<div class="cg-brand-sub">Indian consumer rights assistant</div></span></div>'
    )


def page_header(title: str, lead: str = "", eyebrow: str = "") -> None:
    if eyebrow:
        html(f'<div class="cg-eyebrow">{escape(eyebrow)}</div>')
    st.title(title, anchor=False)
    if lead:
        html(f'<p class="cg-lead">{escape(lead)}</p>')


def note(text: str, icon: str = "info", warning: bool = False) -> None:
    css = "cg-note warn" if warning else "cg-note"
    html(
        f'<div class="{css}" role="note"><span class="cg-ico">{icons.svg(icon, 18)}</span>'
        f"<span>{escape(text)}</span></div>"
    )


def feature_rows(rows: list[tuple[str, str, str]]) -> None:
    """rows: (icon, title, description)"""
    items = "".join(
        f'<div class="cg-feature"><span class="cg-ico">{icons.svg(icon, 20)}</span>'
        f'<div><strong>{escape(title)}</strong><span class="cg-text">{escape(text)}</span></div></div>'
        for icon, title, text in rows
    )
    html(f'<div class="cg-rows">{items}</div>')


def section_heading(title: str, icon: str) -> None:
    html(
        f'<div class="cg-section"><span class="cg-ico">{icons.svg(icon, 19)}</span>'
        f"<span>{escape(title)}</span></div>"
    )


def flash() -> None:
    message = st.session_state.flash
    if message:
        st.session_state.flash = None
        st.info(message)


def footer(pages: dict) -> None:
    with st.container(key="cg_footer"):
        with st.container(horizontal=True):
            st.page_link(pages["home"], label="Home")
            st.page_link(pages["sources"], label="Legal sources")
            st.page_link(pages["guidance"], label="Complaint guidance")
            st.page_link(pages["about"], label="About")
            st.page_link("https://consumerhelpline.gov.in", label="National Consumer Helpline")
        html(f'<div class="cg-footer">{escape(DISCLAIMER)} National Consumer Helpline: 1915.</div>')


def require_sign_in(pages: dict) -> None:
    """Stop the page for signed-out visitors."""
    if session.is_signed_in():
        return
    if st.session_state.get("restore_cookie"):
        st.error("Cannot reach the ConsumerGuard server to confirm your sign-in. Start the backend, then reload.")
        st.stop()
    page_header("Sign in required", "Sign in or create an account to use this page.")
    if st.button("Go to sign in", type="primary", key="ico-log-in__required"):
        st.switch_page(pages["signin"])
    st.stop()


# ---------------------------------------------------------------------------
# Answers and sources
# ---------------------------------------------------------------------------

def split_sections(answer: str) -> tuple[str, list[tuple[str, str]]]:
    """Return (text before the first known heading, [(heading, body), ...])."""
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    known = {name.lower(): name for name in SECTIONS}
    for line in answer.splitlines():
        match = _HEADING.match(line)
        name = known.get(match.group(1).strip().lower()) if match else None
        if name:
            sections.append((name, []))
        elif sections:
            sections[-1][1].append(line)
        else:
            preamble.append(line)
    return "\n".join(preamble).strip(), [(n, "\n".join(b).strip()) for n, b in sections]


def _clean_disclaimer(text: str) -> str:
    return " ".join(text.replace("---", " ").replace("*", " ").split())


def render_analysis(answer: str, message_id: int) -> None:
    preamble, sections = split_sections(answer)
    if not sections:  # unexpected format: show the answer as it is
        st.markdown(safe_markdown(answer))
        return
    if preamble.strip("-* \n"):
        st.markdown(safe_markdown(preamble))

    for name, body in sections:
        title, icon = SECTIONS[name]
        if name == "Important Disclaimer":
            note(_clean_disclaimer(body) or DISCLAIMER)
            continue
        section_heading(title, icon)
        body = re.sub(r"\n?^-{3,}\s*$", "", body, flags=re.MULTILINE).strip()
        if not body:
            st.caption("The assistant returned nothing for this section.")
        elif name == "Complaint Draft":
            _render_draft(body, message_id)
        else:
            st.markdown(safe_markdown(body))


def _render_draft(draft: str, message_id: int) -> None:
    with st.expander("Open the editable draft"):
        st.caption("Replace the [square bracket] placeholders with your details before sending.")
        edited = st.text_area(
            "Complaint draft", value=draft, height=340,
            key=f"cg_draft_{message_id}", label_visibility="collapsed",
        )
        st.download_button(
            "Download as text file", data=edited, file_name="consumer-complaint-draft.txt",
            mime="text/plain", key=f"ico-file-text__download_{message_id}", on_click="ignore",
        )


def parse_sources(sources_json) -> list[dict]:
    try:
        data = json.loads(sources_json or "[]")
    except (TypeError, ValueError):
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def grounding_notices(answer: str, sources: list[dict], earlier: list[str]) -> None:
    """Warn when evidence is thin or a cited number was not in any retrieved passage."""
    passages = [p for s in sources for p in s.get("passages", [])]
    if not sources:
        note(
            "No legal passages were retrieved for this answer, so treat it as general "
            "information only.", "triangle-alert", warning=True,
        )
    elif passages:
        distances = [p["distance"] for p in passages if p.get("distance") is not None]
        if distances and min(distances) > WEAK_DISTANCE:
            note(
                "The knowledge base has no closely matching passage for this question. "
                "Check the sources before relying on the answer.", "triangle-alert", warning=True,
            )

    evidence = [p.get("excerpt", "") for p in passages] + earlier
    sections = [(p.get("section_label"), p.get("section")) for p in passages if p.get("section")]
    missing = unverified_references(answer, evidence, sections)
    if missing and passages:
        note(
            "Could not match these references to the retrieved passages: "
            f"{', '.join(missing)}. Verify them in the official text.",
            "triangle-alert", warning=True,
        )


def passage_location(passage: dict) -> str:
    parts = [f"Source {passage.get('ref')}"] if passage.get("ref") else []
    if passage.get("page"):
        parts.append(f"PDF page {passage['page']}")
    if passage.get("section"):
        parts.append(f"{passage.get('section_label') or 'Section'} {passage['section']}")
    return " · ".join(parts)


def source_heading(source: dict) -> None:
    """Document title, badge, metadata and official link."""
    title = source.get("document_title") or source.get("source") or source.get("filename", "Unknown")
    kind = source.get("source_type", "")
    if kind == "supplementary_txt":
        badge, css = "Supplementary note", "other"
    elif kind == "admin_upload":
        badge, css = "Administrator upload", "other"
    else:
        badge, css = "Official publication", "official"

    meta = [source.get("issuing_authority"), source.get("gazette_reference")]
    if source.get("effective_date"):
        meta.append(f"Effective {source['effective_date']}")
    meta_text = " · ".join(escape(str(m)) for m in meta if m)

    url = str(source.get("source_page") or "")
    link = (
        f' · <a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
        "Official source page</a>"
        if url.lower().startswith(("https://", "http://")) else ""
    )
    html(
        f'<div class="cg-src-title">{escape(title)}<span class="cg-badge {css}">{badge}</span></div>'
        f'<div class="cg-meta">{meta_text}{link}</div>'
    )


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    passage_count = sum(len(s.get("passages", [])) for s in sources)
    label = f"Sources: {len(sources)} document{'s' if len(sources) != 1 else ''}"
    if passage_count:
        label += f", {passage_count} passage{'s' if passage_count != 1 else ''}"

    with st.expander(label):
        st.caption(
            "Retrieved legal evidence: verbatim extracts from the knowledge base. "
            "The explanation outside this box is AI-generated. Section numbers shown here "
            "are detected from the document text."
        )
        for source in sources:
            source_heading(source)
            blocks = "".join(
                f'<div class="cg-passage"><div class="cg-passage-ref">{escape(passage_location(p))}</div>'
                f'<div class="cg-excerpt">{escape(p.get("excerpt", ""))}</div></div>'
                for p in source.get("passages", [])
            )
            html(blocks or "<div class='cg-passage'></div>")
