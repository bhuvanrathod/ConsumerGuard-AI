"""
sources.py
----------
Consumer Rights & Legal Sources: the rights listed in the Consumer Protection
Act, 2019 and the catalogue of documents the assistant searches.
"""

import streamlit as st

from frontend import api_client as api
from frontend.ui import components

# Section 2(9) of the Consumer Protection Act, 2019 (paraphrased).
RIGHTS = (
    ("shield-check", "Safety",
     "To be protected against the marketing of goods, products or services that are hazardous to life and property."),
    ("info", "Information",
     "To be informed about the quality, quantity, potency, purity, standard and price, to protect against unfair trade practices."),
    ("list-checks", "Choice",
     "To be assured, wherever possible, of access to a variety of goods, products or services at competitive prices."),
    ("message-square", "Being heard",
     "To be heard, and to be assured that consumer interests receive due consideration at appropriate forums."),
    ("scale", "Redressal",
     "To seek redressal against unfair trade practices, restrictive trade practices or unscrupulous exploitation."),
    ("book-open", "Awareness", "To consumer awareness."),
)


@st.cache_data(ttl=60, show_spinner=False)
def _catalogue() -> list[dict]:
    result = api.sources()
    if not result["ok"]:
        raise RuntimeError(result["error"])  # errors are not cached
    return result["data"]


def clear_cache() -> None:
    _catalogue.clear()


def render(pages: dict) -> None:
    components.page_header(
        "Consumer rights and legal sources",
        "The assistant answers only from the documents listed here.",
        "Reference",
    )
    rights_tab, documents_tab = st.tabs(["Your consumer rights", "Document catalogue"])
    with rights_tab:
        st.caption("Summarised from Section 2(9), Consumer Protection Act, 2019. Read the official text for exact wording.")
        components.feature_rows(list(RIGHTS))
    with documents_tab:
        _documents()
    components.footer(pages)


def _documents() -> None:
    try:
        with st.spinner("Loading the catalogue…"):
            documents = _catalogue()
    except RuntimeError as exc:
        st.error(str(exc))
        st.button("Try again", key="ico-rotate-ccw__sources")
        return

    term = st.text_input(
        "Filter documents", placeholder="Filter by title, authority or file name",
        key="cg_source_filter", label_visibility="collapsed",
    ).strip().lower()
    if term:
        fields = ("document_title", "short_name", "issuing_authority", "filename", "gazette_reference")
        documents = [d for d in documents if any(term in str(d.get(f, "")).lower() for f in fields)]
    if not documents:
        st.info("No documents match that filter.")
        return

    st.caption(f"{len(documents)} document{'s' if len(documents) != 1 else ''}")
    for document in documents:
        with st.container(border=True):
            components.source_heading(document)
            details = [f"File {document['filename']}", f"{document['chunk_count']} indexed passages"]
            if document.get("publication_date"):
                details.append(f"Published {document['publication_date']}")
            st.caption(" · ".join(details))
            if not document.get("in_force", True):
                components.note(
                    f"Not yet in force. The assistant will not cite it before {document.get('effective_date')}.",
                    "triangle-alert", warning=True,
                )
