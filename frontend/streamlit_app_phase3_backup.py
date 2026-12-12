"""
streamlit_app.py
----------------
ConsumerGuard AI — Modern frontend with conversational follow-up.

Run with:
    streamlit run frontend/streamlit_app.py
"""

import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

# Allow importing app modules
sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st
from app import pipeline

# ---------------------------------------------------------------------------
# Page config — must be first Streamlit call
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="ConsumerGuard AI",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS — dark navy/charcoal theme, teal accents
# ---------------------------------------------------------------------------

st.markdown("""
<style>
/* ---- Base ---- */
[data-testid="stAppViewContainer"] {
    background-color: #0f1117;
    color: #e2e8f0;
}
[data-testid="stSidebar"] {
    background-color: #161b27;
    border-right: 1px solid #2a3347;
}
[data-testid="stSidebar"] * {
    color: #cbd5e1 !important;
}

/* ---- Header branding ---- */
.cg-header {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 20px 0 10px 0;
    border-bottom: 2px solid #1e3a5f;
    margin-bottom: 24px;
}
.cg-header-icon {
    font-size: 2.4rem;
    line-height: 1;
}
.cg-header-title {
    font-size: 1.9rem;
    font-weight: 700;
    color: #e2e8f0;
    letter-spacing: -0.5px;
    margin: 0;
}
.cg-header-subtitle {
    font-size: 0.85rem;
    color: #64b5f6;
    margin: 2px 0 0 0;
    letter-spacing: 0.3px;
}

/* ---- Section cards ---- */
.cg-card {
    background: #1a2235;
    border: 1px solid #2a3347;
    border-radius: 10px;
    padding: 20px 24px;
    margin-bottom: 16px;
}
.cg-card-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: #4fc3f7;
    margin: 0 0 10px 0;
}
.cg-card-body {
    font-size: 0.95rem;
    color: #cbd5e1;
    line-height: 1.65;
}

/* ---- Source badge ---- */
.src-badge {
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 4px;
    margin-left: 6px;
    vertical-align: middle;
}
.src-official   { background: #1a3a2a; color: #4caf88; border: 1px solid #2e6b4a; }
.src-supplement { background: #3a2e1a; color: #d4a062; border: 1px solid #6b4f2e; }

/* ---- Source entry ---- */
.src-entry {
    background: #1a2235;
    border: 1px solid #2a3347;
    border-left: 3px solid #4fc3f7;
    border-radius: 6px;
    padding: 12px 16px;
    margin-bottom: 10px;
}
.src-title { font-size: 0.9rem; font-weight: 600; color: #e2e8f0; }
.src-meta  { font-size: 0.78rem; color: #94a3b8; margin-top: 4px; }
.src-link  { font-size: 0.78rem; color: #4fc3f7; text-decoration: none; }
.src-entry.supplementary { border-left-color: #d4a062; }

/* ---- Chat bubbles ---- */
.chat-user {
    background: #1e3a5f;
    border: 1px solid #2a4a7a;
    border-radius: 10px 10px 2px 10px;
    padding: 12px 16px;
    margin: 8px 0 4px auto;
    max-width: 80%;
    font-size: 0.93rem;
    color: #e2e8f0;
}
.chat-assistant {
    background: #1a2235;
    border: 1px solid #2a3347;
    border-radius: 10px 10px 10px 2px;
    padding: 12px 16px;
    margin: 4px 0 8px 0;
    font-size: 0.93rem;
    color: #cbd5e1;
}

/* ---- Disclaimer ---- */
.cg-disclaimer {
    font-size: 0.75rem;
    color: #64748b;
    border-top: 1px solid #2a3347;
    padding-top: 10px;
    margin-top: 16px;
}

/* ---- Divider ---- */
.cg-divider {
    border: none;
    border-top: 1px solid #2a3347;
    margin: 20px 0;
}

/* ---- Accent text ---- */
.teal { color: #4fc3f7; }

/* ---- Sidebar title ---- */
.sb-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: #e2e8f0 !important;
    margin-bottom: 2px;
}
.sb-sub {
    font-size: 0.75rem;
    color: #64b5f6 !important;
    margin-bottom: 12px;
}

/* ---- Input label ---- */
.cg-label {
    font-size: 0.85rem;
    font-weight: 600;
    color: #94a3b8;
    margin-bottom: 6px;
    letter-spacing: 0.3px;
}

/* ---- Streamlit overrides ---- */
.stTextArea textarea, .stTextInput input {
    background-color: #1a2235 !important;
    border: 1px solid #2a3347 !important;
    color: #e2e8f0 !important;
    border-radius: 8px !important;
}
.stTextArea textarea:focus, .stTextInput input:focus {
    border-color: #4fc3f7 !important;
    box-shadow: 0 0 0 2px rgba(79, 195, 247, 0.15) !important;
}
div[data-testid="stChatInput"] textarea {
    background-color: #1a2235 !important;
    border: 1px solid #2a3347 !important;
    color: #e2e8f0 !important;
}
.stButton > button {
    background-color: #0e7490 !important;
    color: #ffffff !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    padding: 0.5rem 1.2rem !important;
    transition: background 0.2s !important;
}
.stButton > button:hover {
    background-color: #0891b2 !important;
}
.stButton > button[kind="secondary"] {
    background-color: #1e2d3d !important;
    color: #94a3b8 !important;
    border: 1px solid #2a3347 !important;
}
[data-testid="stExpander"] {
    background-color: #1a2235 !important;
    border: 1px solid #2a3347 !important;
    border-radius: 8px !important;
}
[data-testid="stExpander"] summary {
    color: #94a3b8 !important;
    font-size: 0.85rem !important;
}
[data-testid="stTabs"] [data-testid="stTab"] {
    color: #64748b !important;
    font-size: 0.85rem !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #4fc3f7 !important;
    border-bottom-color: #4fc3f7 !important;
}
/* Spinner / status */
[data-testid="stStatusContainer"] {
    background-color: #1a2235 !important;
    border: 1px solid #2a3347 !important;
}
/* Warning / info / error boxes */
[data-testid="stAlert"] {
    border-radius: 8px !important;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------

def _init_state():
    defaults = {
        "original_complaint": None,   # str — set when first complaint submitted
        "initial_result":     None,   # dict — {answer, sources} from pipeline.run()
        "chat_history":       [],     # list[dict] — {role, content, sources?}
        "phase":              "input",# "input" | "analysis" | "chat"
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# ---------------------------------------------------------------------------
# Helper: render source list
# ---------------------------------------------------------------------------

def render_sources(sources: list[dict], key_prefix: str = ""):
    if not sources:
        st.markdown('<p style="color:#64748b;font-size:0.82rem;">No source documents retrieved.</p>',
                    unsafe_allow_html=True)
        return
    for i, src in enumerate(sources):
        title   = src.get("document_title") or src.get("source", "unknown")
        short   = src.get("short_name", "")
        auth    = src.get("issuing_authority", "")
        gazette = src.get("gazette_reference", "")
        eff     = src.get("effective_date", "")
        url     = src.get("source_page", "")
        stype   = src.get("source_type", "")

        is_supp = stype == "supplementary_txt"
        badge_cls  = "src-supplement" if is_supp else "src-official"
        badge_text = "Supplementary" if is_supp else "Official"
        entry_cls  = "src-entry supplementary" if is_supp else "src-entry"

        display = title
        if short and short != title:
            display = f"{title} <span style='color:#64748b;font-size:0.8rem;'>({short})</span>"

        meta_parts = []
        if auth:    meta_parts.append(auth)
        if gazette: meta_parts.append(gazette)
        if eff:     meta_parts.append(f"Effective: {eff}")

        link_html = f'<a class="src-link" href="{url}" target="_blank">View official document ↗</a>' if url else ""

        st.markdown(f"""
<div class="{entry_cls}">
  <div class="src-title">
    {display}
    <span class="src-badge {badge_cls}">{badge_text}</span>
  </div>
  <div class="src-meta">{" · ".join(meta_parts)}</div>
  {link_html}
</div>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helper: parse and render the structured initial analysis
# ---------------------------------------------------------------------------

SECTION_HEADERS = [
    "## Complaint Category",
    "## Summary of Your Situation",
    "## Relevant Legal Provisions",
    "## Recommended Actions",
    "## Evidence Checklist",
    "## Escalation Path",
    "## Complaint Draft",
    "## Important Disclaimer",
]

SECTION_META = {
    "## Complaint Category":       ("🏷️", "Complaint Category"),
    "## Summary of Your Situation":("📋", "Summary of Your Situation"),
    "## Relevant Legal Provisions":("⚖️", "Relevant Legal Provisions"),
    "## Recommended Actions":      ("📌", "Recommended Actions"),
    "## Evidence Checklist":       ("📂", "Evidence Checklist"),
    "## Escalation Path":          ("🔼", "Escalation Path"),
    "## Complaint Draft":          ("📝", "Complaint Draft"),
    "## Important Disclaimer":     ("ℹ️", "Disclaimer"),
}


def _split_sections(answer: str) -> dict[str, str]:
    """Split the answer text into a dict keyed by section header."""
    sections = {}
    current_header = None
    current_lines = []

    for line in answer.splitlines():
        stripped = line.strip()
        matched = None
        for h in SECTION_HEADERS:
            if stripped.startswith(h.lstrip("#").strip()) or stripped == h:
                matched = h
                break
            # Also match the raw ## header
            if stripped == h:
                matched = h
                break
        # More robust: check if line starts with the ## marker
        for h in SECTION_HEADERS:
            if stripped.startswith(h):
                matched = h
                break

        if matched:
            if current_header is not None:
                sections[current_header] = "\n".join(current_lines).strip()
            current_header = matched
            current_lines = []
        else:
            if current_header is not None:
                current_lines.append(line)

    if current_header is not None:
        sections[current_header] = "\n".join(current_lines).strip()

    return sections


def render_analysis(result: dict):
    """Render the structured initial analysis in tabbed cards."""
    answer = result.get("answer", "")
    sources = result.get("sources", [])

    sections = _split_sections(answer)

    # --- Top row: category + summary ---
    col1, col2 = st.columns([1, 2])
    with col1:
        cat_text = sections.get("## Complaint Category", "")
        st.markdown(f"""
<div class="cg-card">
  <div class="cg-card-title">🏷️ Complaint Category</div>
  <div class="cg-card-body">{cat_text}</div>
</div>""", unsafe_allow_html=True)

    with col2:
        sum_text = sections.get("## Summary of Your Situation", "")
        st.markdown(f"""
<div class="cg-card">
  <div class="cg-card-title">📋 Summary</div>
  <div class="cg-card-body">{sum_text}</div>
</div>""", unsafe_allow_html=True)

    # --- Tabs for the detail sections ---
    tab_labels = [
        "⚖️ Legal Provisions",
        "📌 Actions",
        "📂 Evidence",
        "🔼 Escalation",
    ]
    tabs = st.tabs(tab_labels)

    section_map = [
        "## Relevant Legal Provisions",
        "## Recommended Actions",
        "## Evidence Checklist",
        "## Escalation Path",
    ]
    for tab, header in zip(tabs, section_map):
        with tab:
            content = sections.get(header, "")
            if content:
                st.markdown(content)
            else:
                st.markdown('<p style="color:#64748b;">No content in this section.</p>',
                            unsafe_allow_html=True)

    st.markdown('<hr class="cg-divider">', unsafe_allow_html=True)

    # --- Complaint Draft --- (editable)
    draft_text = sections.get("## Complaint Draft", "")
    with st.expander("📝 Complaint Draft — click to expand and edit", expanded=False):
        if draft_text:
            st.markdown(
                '<p style="font-size:0.8rem;color:#64748b;margin-bottom:8px;">'
                'Replace <code>[square bracket]</code> placeholders with your details. '
                'Select all (Ctrl+A) and copy to use in an email or letter.</p>',
                unsafe_allow_html=True,
            )
            st.text_area(
                label="",
                value=draft_text,
                height=320,
                key="complaint_draft_area",
                label_visibility="collapsed",
            )
        else:
            st.info("No complaint draft was generated for this analysis.")

    # --- Sources ---
    with st.expander("📄 Retrieved Sources", expanded=False):
        render_sources(sources, key_prefix="initial")

    # --- Disclaimer ---
    disclaimer = sections.get("## Important Disclaimer", "")
    if disclaimer:
        clean = disclaimer.replace("---", "").strip().strip("*")
        st.markdown(f'<div class="cg-disclaimer">{clean}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown('<div class="sb-title">⚖️ ConsumerGuard AI</div>', unsafe_allow_html=True)
    st.markdown('<div class="sb-sub">Indian Consumer Rights Assistant</div>', unsafe_allow_html=True)

    st.divider()

    with st.expander("How to Use", expanded=True):
        st.markdown("""
1. **Describe** your complaint in detail below.
2. Click **Analyse Complaint** to get legal guidance.
3. Use **Follow-up** chat to ask specific questions.
4. Review and **edit the complaint draft** before filing.
5. Click **New Conversation** to start over.
        """)

    st.divider()

    with st.expander("About"):
        st.markdown("""
ConsumerGuard AI uses a local knowledge base of **Indian consumer protection laws** to provide structured, legally-grounded guidance.

It **does not** replace a qualified lawyer. Always verify advice with an authorised consumer advocate or the [National Consumer Helpline](https://consumerhelpline.gov.in).
        """)

    st.divider()

    with st.expander("🔧 Knowledge Base Maintenance"):
        st.markdown("**For project maintainers only.**\n\nEach operation may take 30–60 seconds.")
        st.warning(
            "Internet access required. After re-indexing, **restart the app**.",
            icon="⚠️",
        )

        if st.button("⬇️ Download / Refresh Source Documents", key="btn_fetch"):
            with st.status("Downloading source documents…", expanded=True) as fetch_status:
                st.write("Running `scripts/fetch_sources.py`…")
                try:
                    proc = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "fetch_sources.py")],
                        capture_output=True, text=True, timeout=180,
                        cwd=str(PROJECT_ROOT),
                    )
                    output = proc.stdout + ("\n" + proc.stderr if proc.stderr.strip() else "")
                    st.code(output, language="text")
                    if proc.returncode == 0:
                        fetch_status.update(label="Download complete.", state="complete", expanded=False)
                        st.success("Source documents downloaded successfully.")
                    else:
                        fetch_status.update(label="Finished with errors.", state="error", expanded=True)
                        st.error(f"fetch_sources.py exited with code {proc.returncode}.")
                except subprocess.TimeoutExpired:
                    fetch_status.update(label="Timed out.", state="error", expanded=True)
                    st.error("Timed out after 3 minutes.")
                except Exception as exc:
                    fetch_status.update(label="Error.", state="error", expanded=True)
                    st.error(f"Could not run fetch script: {exc}")

        if st.button("🗂️ Re-index Knowledge Base", key="btn_ingest"):
            with st.status("Re-indexing…", expanded=True) as ingest_status:
                st.write("Running `scripts/ingest.py`…")
                try:
                    proc = subprocess.run(
                        [sys.executable, str(SCRIPTS_DIR / "ingest.py")],
                        capture_output=True, text=True, timeout=300,
                        cwd=str(PROJECT_ROOT),
                    )
                    output = proc.stdout + ("\n" + proc.stderr if proc.stderr.strip() else "")
                    st.code(output, language="text")
                    if proc.returncode == 0:
                        ingest_status.update(label="Re-indexing complete.", state="complete", expanded=False)
                        st.success("Knowledge base re-indexed. Restart the app to use the new index.")
                    else:
                        ingest_status.update(label="Finished with errors.", state="error", expanded=True)
                        st.error(f"ingest.py exited with code {proc.returncode}.")
                except subprocess.TimeoutExpired:
                    ingest_status.update(label="Timed out.", state="error", expanded=True)
                    st.error("Timed out after 5 minutes.")
                except Exception as exc:
                    ingest_status.update(label="Error.", state="error", expanded=True)
                    st.error(f"Could not run ingest script: {exc}")

    st.divider()
    st.markdown(
        '<p style="font-size:0.72rem;color:#475569;text-align:center;">'
        'Informational guidance only — not legal advice.</p>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Main header
# ---------------------------------------------------------------------------

st.markdown("""
<div class="cg-header">
  <div class="cg-header-icon">⚖️</div>
  <div>
    <div class="cg-header-title">ConsumerGuard AI</div>
    <div class="cg-header-subtitle">AI-powered Indian Consumer Rights Assistant · Powered by Gemini</div>
  </div>
</div>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Phase: INPUT — complaint submission form
# ---------------------------------------------------------------------------

if st.session_state.phase == "input":

    st.markdown('<p class="cg-label">Describe your consumer complaint</p>', unsafe_allow_html=True)

    complaint_text = st.text_area(
        label="complaint",
        placeholder=(
            "Be specific — include what you bought, where you bought it, when, "
            "what went wrong, and what the seller/manufacturer said.\n\n"
            "Example: I bought a refrigerator from Flipkart on 15 October 2026. "
            "It stopped cooling after 3 weeks. The seller refused to replace it and "
            "the manufacturer says the warranty does not cover this defect."
        ),
        height=180,
        label_visibility="collapsed",
        key="complaint_text_input",
    )

    col_btn, col_tip = st.columns([2, 5])
    with col_btn:
        analyse_clicked = st.button(
            "Analyse Complaint →",
            type="primary",
            use_container_width=True,
            key="btn_analyse",
        )
    with col_tip:
        st.markdown(
            '<p style="font-size:0.8rem;color:#64748b;padding-top:10px;">'
            'The more detail you provide, the more accurate the guidance will be.</p>',
            unsafe_allow_html=True,
        )

    if analyse_clicked:
        if not complaint_text.strip():
            st.warning("Please describe your complaint before submitting.")
        else:
            with st.spinner("Retrieving legal provisions and generating analysis…"):
                try:
                    result = pipeline.run(complaint_text.strip())
                    st.session_state.original_complaint = complaint_text.strip()
                    st.session_state.initial_result = result
                    # Seed chat history with the initial exchange
                    st.session_state.chat_history = [
                        {"role": "user",      "content": complaint_text.strip()},
                        {"role": "assistant", "content": result["answer"],
                         "sources": result["sources"]},
                    ]
                    st.session_state.phase = "analysis"
                    st.rerun()
                except RuntimeError as exc:
                    exc_msg = str(exc)
                    if "temporarily unavailable" in exc_msg or "Gemini" in exc_msg:
                        st.error(f"**AI service temporarily unavailable.**\n\n{exc_msg}")
                    else:
                        st.error(f"**Knowledge base not ready.**\n\n{exc_msg}")
                except ValueError as exc:
                    st.error(f"**Configuration error.**\n\n{exc}")
                except Exception as exc:
                    st.error(f"**An unexpected error occurred.**\n\n{exc}")

# ---------------------------------------------------------------------------
# Phase: ANALYSIS — show structured result + transition to chat
# ---------------------------------------------------------------------------

elif st.session_state.phase == "analysis":

    # Action bar
    col_hd, col_btn = st.columns([5, 1])
    with col_hd:
        st.markdown(
            '<p style="color:#94a3b8;font-size:0.85rem;">'
            '<span class="teal">Complaint analysed.</span> '
            'Ask follow-up questions below, or start a new conversation.</p>',
            unsafe_allow_html=True,
        )
    with col_btn:
        if st.button("New Conversation", key="btn_new_analysis", type="secondary"):
            for k in ["original_complaint", "initial_result", "chat_history"]:
                st.session_state[k] = None if k != "chat_history" else []
            st.session_state.phase = "input"
            st.rerun()

    st.markdown('<hr class="cg-divider">', unsafe_allow_html=True)

    # Original complaint pill
    st.markdown(
        f'<div style="background:#1e3a5f;border:1px solid #2a4a7a;border-radius:8px;'
        f'padding:10px 16px;margin-bottom:16px;font-size:0.85rem;color:#94a3b8;">'
        f'<strong style="color:#4fc3f7;">Your complaint:</strong> '
        f'{st.session_state.original_complaint[:300]}'
        f'{"…" if len(st.session_state.original_complaint) > 300 else ""}'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Structured analysis
    render_analysis(st.session_state.initial_result)

    st.markdown('<hr class="cg-divider">', unsafe_allow_html=True)

    # Transition to chat
    st.markdown(
        '<p style="color:#4fc3f7;font-size:0.88rem;font-weight:600;margin-bottom:8px;">'
        '💬 Ask a follow-up question</p>',
        unsafe_allow_html=True,
    )

    followup_input = st.chat_input(
        "Ask a specific question about your complaint…",
        key="chat_input_analysis",
    )

    if followup_input and followup_input.strip():
        st.session_state.phase = "chat"
        # Append user's follow-up to history before rerunning
        st.session_state.chat_history.append(
            {"role": "user", "content": followup_input.strip()}
        )
        # Run pipeline immediately
        with st.spinner("Retrieving relevant provisions…"):
            try:
                fu_result = pipeline.run_followup(
                    original_complaint=st.session_state.original_complaint,
                    followup_question=followup_input.strip(),
                    chat_history=st.session_state.chat_history[:-1],  # exclude the just-added user msg
                )
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": fu_result["answer"],
                    "sources": fu_result["sources"],
                })
            except Exception as exc:
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": f"⚠️ Error: {exc}",
                    "sources": [],
                })
        st.rerun()

# ---------------------------------------------------------------------------
# Phase: CHAT — conversational view
# ---------------------------------------------------------------------------

elif st.session_state.phase == "chat":

    # Action bar
    col_hd, col_btn = st.columns([5, 1])
    with col_hd:
        st.markdown(
            '<p style="color:#94a3b8;font-size:0.85rem;">'
            'Conversation in progress. '
            '<a href="#" style="color:#4fc3f7;">Scroll up for the full initial analysis.</a></p>',
            unsafe_allow_html=True,
        )
    with col_btn:
        if st.button("New Conversation", key="btn_new_chat", type="secondary"):
            for k in ["original_complaint", "initial_result", "chat_history"]:
                st.session_state[k] = None if k != "chat_history" else []
            st.session_state.phase = "input"
            st.rerun()

    st.markdown('<hr class="cg-divider">', unsafe_allow_html=True)

    # Original complaint pill
    st.markdown(
        f'<div style="background:#1e3a5f;border:1px solid #2a4a7a;border-radius:8px;'
        f'padding:10px 16px;margin-bottom:16px;font-size:0.85rem;color:#94a3b8;">'
        f'<strong style="color:#4fc3f7;">Original complaint:</strong> '
        f'{st.session_state.original_complaint[:200]}'
        f'{"…" if len(st.session_state.original_complaint) > 200 else ""}'
        f'</div>',
        unsafe_allow_html=True,
    )

    # --- Initial analysis in a collapsed expander ---
    with st.expander("📊 View full initial analysis", expanded=False):
        if st.session_state.initial_result:
            render_analysis(st.session_state.initial_result)

    st.markdown('<hr class="cg-divider">', unsafe_allow_html=True)
    st.markdown(
        '<p style="color:#4fc3f7;font-size:0.85rem;font-weight:600;margin-bottom:4px;">'
        '💬 Conversation</p>',
        unsafe_allow_html=True,
    )

    # --- Render chat history ---
    # Show all turns after the first pair (initial complaint + initial answer)
    followup_turns = st.session_state.chat_history[2:]  # skip initial complaint + analysis

    for turn in followup_turns:
        role = turn.get("role", "user")
        content = turn.get("content", "")
        turn_sources = turn.get("sources", [])

        if role == "user":
            with st.chat_message("user"):
                st.markdown(content)
        else:
            with st.chat_message("assistant"):
                st.markdown(content)
                if turn_sources:
                    with st.expander(f"📄 Sources ({len(turn_sources)})", expanded=False):
                        render_sources(turn_sources, key_prefix=f"chat_{id(turn)}")

    # --- Follow-up input ---
    followup_input = st.chat_input(
        "Ask another question about your complaint…",
        key="chat_input_chat",
    )

    if followup_input and followup_input.strip():
        st.session_state.chat_history.append(
            {"role": "user", "content": followup_input.strip()}
        )
        with st.spinner("Retrieving relevant provisions…"):
            try:
                fu_result = pipeline.run_followup(
                    original_complaint=st.session_state.original_complaint,
                    followup_question=followup_input.strip(),
                    chat_history=st.session_state.chat_history[:-1],
                )
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": fu_result["answer"],
                    "sources": fu_result["sources"],
                })
            except Exception as exc:
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": f"⚠️ Error generating response: {exc}",
                    "sources": [],
                })
        st.rerun()
