"""
streamlit_app.py
----------------
ConsumerGuard AI — Streamlit frontend.

Run with:
    streamlit run frontend/streamlit_app.py
"""

import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# Allow importing app modules when running from the project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app import pipeline

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="ConsumerGuard AI",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("ConsumerGuard AI")
    st.markdown("**Indian Consumer Rights Assistant**")
    st.divider()

    st.subheader("How to Use")
    st.markdown(
        """
1. Type your consumer complaint in the text box on the right.
2. Be specific — include what you bought, where, when, and what went wrong.
3. Click **Get Legal Guidance**.
4. Review the structured response and the sources it was based on.
        """
    )

    st.divider()

    st.subheader("About")
    st.markdown(
        """
ConsumerGuard AI uses a local knowledge base of Indian consumer protection laws
to provide structured, legally-grounded guidance.

It **does not** replace a qualified lawyer. Always verify advice with an authorised
consumer advocate or the [National Consumer Helpline](https://consumerhelpline.gov.in).
        """
    )

    st.divider()

    with st.expander("🔧 Knowledge Base Maintenance"):
        st.markdown(
            """
**For project maintainers only.**

Use these buttons to refresh the local knowledge base.
Each operation may take 30–60 seconds.
Only run one at a time.
            """
        )
        st.warning(
            "Internet access is required to download source documents. "
            "After re-indexing, **restart the Streamlit app** to reload the new embeddings.",
            icon="⚠️",
        )

        # --- Button 1: Download / refresh PDFs ---
        if st.button("⬇️ Download / Refresh Source Documents", key="btn_fetch"):
            with st.status("Downloading source documents…", expanded=True) as fetch_status:
                st.write("Running `scripts/fetch_sources.py`…")
                try:
                    proc = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "fetch_sources.py")],
                        capture_output=True,
                        text=True,
                        timeout=180,
                        cwd=str(PROJECT_ROOT),
                    )
                    output = proc.stdout + ("\n" + proc.stderr if proc.stderr.strip() else "")
                    st.code(output, language="text")
                    if proc.returncode == 0:
                        fetch_status.update(
                            label="Download complete.", state="complete", expanded=False
                        )
                        st.success("Source documents downloaded successfully.")
                    else:
                        fetch_status.update(
                            label="Download finished with errors.", state="error", expanded=True
                        )
                        st.error(
                            f"fetch_sources.py exited with code {proc.returncode}. "
                            "Check the output above."
                        )
                except subprocess.TimeoutExpired:
                    fetch_status.update(label="Timed out.", state="error", expanded=True)
                    st.error("Download timed out after 3 minutes. Check your internet connection.")
                except Exception as exc:
                    fetch_status.update(label="Error.", state="error", expanded=True)
                    st.error(f"Could not run fetch script: {exc}")

        # --- Button 2: Re-index knowledge base ---
        if st.button("🗂️ Re-index Knowledge Base", key="btn_ingest"):
            with st.status("Re-indexing knowledge base…", expanded=True) as ingest_status:
                st.write("Running `scripts/ingest.py`…")
                try:
                    proc = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "ingest.py")],
                        capture_output=True,
                        text=True,
                        timeout=300,
                        cwd=str(PROJECT_ROOT),
                    )
                    output = proc.stdout + ("\n" + proc.stderr if proc.stderr.strip() else "")
                    st.code(output, language="text")
                    if proc.returncode == 0:
                        ingest_status.update(
                            label="Re-indexing complete.", state="complete", expanded=False
                        )
                        st.success(
                            "Knowledge base re-indexed. "
                            "Restart the Streamlit app to use the new index."
                        )
                    else:
                        ingest_status.update(
                            label="Re-indexing finished with errors.", state="error", expanded=True
                        )
                        st.error(
                            f"ingest.py exited with code {proc.returncode}. "
                            "Check the output above."
                        )
                except subprocess.TimeoutExpired:
                    ingest_status.update(label="Timed out.", state="error", expanded=True)
                    st.error("Re-indexing timed out after 5 minutes.")
                except Exception as exc:
                    ingest_status.update(label="Error.", state="error", expanded=True)
                    st.error(f"Could not run ingest script: {exc}")

    st.divider()

    st.caption(
        "⚖️ This tool provides informational guidance only. "
        "It is not a substitute for professional legal advice."
    )

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------

st.title("⚖️ ConsumerGuard AI")
st.markdown(
    "**Get structured, legally-grounded guidance on your Indian consumer complaint.**  "
    "Powered by Indian consumer protection laws and the Gemini API."
)

st.divider()

complaint_input = st.text_area(
    label="Describe your consumer complaint",
    placeholder=(
        "Example: I bought a refrigerator from an online store two months ago. "
        "It stopped cooling after three weeks. The seller refused to replace it and "
        "the manufacturer says the warranty does not cover this defect. "
        "What are my rights and what should I do?"
    ),
    height=180,
    key="complaint_input",
)

submit_button = st.button("Get Legal Guidance", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Pipeline execution
# ---------------------------------------------------------------------------

if submit_button:
    if not complaint_input.strip():
        st.warning("Please describe your complaint before submitting.")
    else:
        with st.spinner("Analysing your complaint and retrieving relevant legal provisions…"):
            try:
                result = pipeline.run(complaint_input.strip())
            except RuntimeError as exc:
                st.error(
                    f"**Knowledge base not ready.**\n\n{exc}"
                )
                st.stop()
            except ValueError as exc:
                st.error(
                    f"**Configuration error.**\n\n{exc}"
                )
                st.stop()
            except Exception as exc:
                st.error(
                    f"**An unexpected error occurred.**\n\n{exc}\n\n"
                    "Please check your API key and try again."
                )
                st.stop()

        st.divider()

        # ------------------------------------------------------------------
        # Split answer: show main response as markdown, complaint draft as
        # an editable text area so the user can customise and copy it.
        # ------------------------------------------------------------------
        DRAFT_HEADER = "## Complaint Draft"
        NEXT_HEADER = "## Important Disclaimer"

        answer_text = result["answer"]

        if DRAFT_HEADER in answer_text:
            before_draft, rest = answer_text.split(DRAFT_HEADER, 1)
            # Separate the draft body from the disclaimer that follows
            if NEXT_HEADER in rest:
                draft_body, after_draft = rest.split(NEXT_HEADER, 1)
                main_response = before_draft.rstrip() + "\n\n" + NEXT_HEADER + after_draft
            else:
                draft_body = rest
                main_response = before_draft.rstrip()
            complaint_draft = draft_body.strip()
        else:
            main_response = answer_text
            complaint_draft = None

        st.markdown(main_response)

        st.subheader("📝 Complaint Draft")
        if complaint_draft:
            st.text_area(
                label="Edit and copy this complaint letter before sending:",
                value=complaint_draft,
                height=380,
                key="complaint_draft_area",
                help=(
                    "Replace the [square bracket] placeholders with your actual details. "
                    "Select all text (Ctrl+A / Cmd+A) and copy to use in an email or letter."
                ),
            )
        else:
            st.info(
                "The model did not generate a complaint draft for this complaint. "
                "Try re-submitting with more specific details."
            )

        with st.expander("📄 Sources (retrieved from local knowledge base)"):
            if result["sources"]:
                for src in result["sources"]:
                    title = src.get("document_title") or src.get("source", "unknown")
                    short = src.get("short_name", "")
                    authority = src.get("issuing_authority", "")
                    gazette = src.get("gazette_reference", "")
                    eff_date = src.get("effective_date", "")
                    src_page = src.get("source_page", "")
                    src_type = src.get("source_type", "")

                    display_title = f"**{title}**"
                    if short and short != title:
                        display_title += f" *({short})*"

                    st.markdown(display_title)
                    if authority:
                        st.markdown(f"&nbsp;&nbsp;Issuing Authority: {authority}")
                    if gazette:
                        st.markdown(f"&nbsp;&nbsp;Gazette Reference: {gazette}")
                    if eff_date:
                        st.markdown(f"&nbsp;&nbsp;Effective Date: {eff_date}")
                    if src_page:
                        st.markdown(f"&nbsp;&nbsp;[View official document]({src_page})")
                    if src_type == "supplementary_txt":
                        st.caption(
                            "ℹ️ Supplementary reference — not an official government publication."
                        )
                    st.divider()
            else:
                st.markdown("No source documents were retrieved for this query.")
