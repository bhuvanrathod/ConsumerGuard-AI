"""
theme.py
--------
Application stylesheet.

Colours for native widgets come from .streamlit/config.toml. The rules here are
derived from `currentColor`, so they work in both the light and dark themes.

Icons: give a widget a key starting "ico-<lucide-name>__" and its button shows
that icon.
"""

import streamlit as st

from frontend.ui import icons

_BUTTON_ICONS = (
    "square-pen", "message-square", "book-open", "compass", "info",
    "layout-dashboard", "settings", "log-out", "log-in", "user-plus", "pencil",
    "trash-2", "ellipsis", "rotate-ccw", "upload", "refresh-cw", "search",
    "arrow-right", "house", "sun", "moon", "external-link", "file-text",
)

_CSS = """
:root {
  --cg-brand: #1D4ED8;
  --cg-accent: color-mix(in srgb, #2563EB 68%, currentColor);
  --cg-line: color-mix(in srgb, currentColor 13%, transparent);
  --cg-tint: color-mix(in srgb, currentColor 4%, transparent);
  --cg-tint-brand: color-mix(in srgb, #2563EB 10%, transparent);
}

/* ---- Page frame ---- */
[data-testid="stMainBlockContainer"] { max-width: 56rem; padding-top: 3.5rem; padding-bottom: 5rem; }
[data-testid="stBottomBlockContainer"] { max-width: 56rem; }
.st-key-cg_scripts { display: none; }
h1, h2, h3 { letter-spacing: -0.015em; }

/* Streamlit pulls Markdown blocks up by 1rem; custom blocks manage their own spacing. */
[data-testid="stMarkdownContainer"]:has([class^="cg-"]) { margin-bottom: 0; }
[data-testid="stSidebarHeader"] { height: 2.75rem; margin-bottom: 0; }

/* ---- Lucide icons on buttons ---- */
[class*="st-key-ico-"] button::before {
  content: ""; flex: 0 0 auto; width: 1.1rem; height: 1.1rem; margin-right: 0.55rem;
  background-color: currentColor;
  -webkit-mask: var(--cg-icon) center / contain no-repeat;
  mask: var(--cg-icon) center / contain no-repeat;
}

/* ---- Inline icons ---- */
.cg-ico { display: inline-flex; flex: 0 0 auto; color: var(--cg-accent); }

/* ---- Brand ---- */
.cg-brand { display: flex; align-items: center; gap: 0.65rem; padding: 0 0 0.75rem; }
.cg-mark {
  display: inline-flex; align-items: center; justify-content: center;
  width: 2.1rem; height: 2.1rem; border-radius: 8px; background: var(--cg-brand); color: #fff;
}
.cg-brand-name { font-weight: 700; font-size: 1.04rem; line-height: 1.2; }
.cg-brand-sub { font-size: 0.74rem; opacity: 0.7; }

/* ---- Sidebar ---- */
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.35rem; }
[data-testid="stSidebar"] .stButton button { justify-content: flex-start; text-align: left; }
[data-testid="stSidebar"] .stButton button > div { justify-content: flex-start; min-width: 0; }
[data-testid="stSidebar"] .stButton button[kind="primary"] { justify-content: center; }
[data-testid="stSidebar"] .stButton button[kind="primary"] > div { justify-content: center; }
[data-testid="stSidebar"] .stButton button[kind="tertiary"] {
  width: 100%; padding: 0.42rem 0.6rem; border-radius: 8px; color: inherit;
}
[data-testid="stSidebar"] .stButton button[kind="tertiary"]:hover { background: var(--cg-tint-brand); color: inherit; }
[class*="st-key-"][class*="__active"] button[kind="tertiary"] {
  background: var(--cg-tint-brand); box-shadow: inset 3px 0 0 var(--cg-brand); font-weight: 600;
}
.cg-group {
  font-size: 0.72rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.07em;
  opacity: 0.62; padding: 0.6rem 0.6rem 0.1rem;
}
[class*="st-key-cg_row_"] { flex-wrap: nowrap; align-items: center; gap: 0.15rem; }
[class*="st-key-cg_row_"] > div:first-child { flex: 1 1 auto; min-width: 0; }
[class*="st-key-cg_row_"] .stButton button p {
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: 0.89rem;
}
[class*="st-key-cg_row_"] .stButton button [data-testid="stMarkdownContainer"] { min-width: 0; overflow: hidden; }
[class*="st-key-ico-ellipsis__"] button { border: 0; background: transparent; padding: 0.3rem 0.45rem; min-height: 0; }
[class*="st-key-ico-ellipsis__"] button::before { margin: 0; }
[class*="st-key-ico-ellipsis__"] button:hover { background: var(--cg-tint-brand); }
/* The trigger is icon-only; hide Streamlit's chevron. */
[class*="st-key-ico-ellipsis__"] button [data-testid="stIconMaterial"] { display: none; }
/* Close the row menu visually once it has opened a dialog. */
body:has([data-testid="stDialog"]) [data-testid="stPopoverBody"] { display: none; }
.cg-user { display: flex; align-items: center; gap: 0.65rem; padding: 0.35rem 0.1rem; min-width: 0; }
.cg-avatar {
  display: inline-flex; align-items: center; justify-content: center; flex: 0 0 auto;
  width: 2.1rem; height: 2.1rem; border-radius: 50%; background: var(--cg-tint-brand);
  color: var(--cg-accent); font-weight: 700;
}
.cg-user-text { min-width: 0; }
.cg-user-name, .cg-user-mail { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cg-user-name { font-weight: 600; font-size: 0.9rem; }
.cg-user-mail { font-size: 0.76rem; opacity: 0.7; }

/* ---- Page headings ---- */
.cg-eyebrow {
  font-size: 0.76rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.09em;
  color: var(--cg-accent); margin-bottom: 0.35rem;
}
.cg-lead { font-size: 1.04rem; opacity: 0.82; line-height: 1.65; max-width: 44rem; }

/* ---- Feature rows (landing, about) ---- */
.cg-rows { border-top: 1px solid var(--cg-line); margin: 0.5rem 0 1.5rem; }
.cg-feature { display: flex; gap: 0.9rem; padding: 0.95rem 0.1rem; border-bottom: 1px solid var(--cg-line); }
.cg-feature .cg-ico { margin-top: 0.15rem; }
.cg-feature strong { display: block; margin-bottom: 0.1rem; }
.cg-feature span.cg-text { opacity: 0.8; font-size: 0.93rem; line-height: 1.55; }

/* ---- Conversation ---- */
.cg-speaker {
  font-size: 0.74rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.07em; opacity: 0.62;
}
[class*="st-key-cg_msg_user_"] {
  background: var(--cg-tint-brand); border: 1px solid var(--cg-line); border-radius: 12px;
  padding: 0.8rem 1rem; margin-top: 0.6rem;
}
.cg-user-body { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
[class*="st-key-cg_msg_assistant_"] { padding: 0.35rem 0.1rem 0.6rem; }
.cg-section {
  display: flex; align-items: center; gap: 0.55rem; font-weight: 650; font-size: 1.02rem;
  border-top: 1px solid var(--cg-line); padding-top: 0.95rem; margin-top: 0.4rem;
}
.cg-note {
  display: flex; gap: 0.7rem; align-items: flex-start; border: 1px solid var(--cg-line);
  border-left: 3px solid var(--cg-brand); border-radius: 8px; background: var(--cg-tint);
  padding: 0.75rem 0.9rem; font-size: 0.86rem; line-height: 1.55; margin: 0.4rem 0;
}
.cg-note.warn { border-left-color: #D97706; }
.cg-note.warn .cg-ico { color: #D97706; }
.cg-fine { font-size: 0.76rem; opacity: 0.65; text-align: center; }

/* ---- Sources ---- */
.cg-src-title { font-weight: 650; line-height: 1.4; }
.cg-meta { font-size: 0.8rem; opacity: 0.74; margin-top: 0.15rem; }
.cg-badge {
  display: inline-block; font-size: 0.68rem; font-weight: 650; letter-spacing: 0.03em;
  border: 1px solid var(--cg-line); border-radius: 999px; padding: 0.05rem 0.55rem;
  margin-left: 0.45rem; vertical-align: 0.1rem; white-space: nowrap;
}
.cg-badge.official { color: color-mix(in srgb, #15803D 65%, currentColor); }
.cg-badge.other { color: color-mix(in srgb, #B45309 65%, currentColor); }
.cg-passage { margin: 0.55rem 0 0.8rem; }
.cg-passage-ref { font-size: 0.76rem; font-weight: 600; color: var(--cg-accent); }
.cg-excerpt {
  border-left: 2px solid var(--cg-line); padding: 0.15rem 0 0.15rem 0.75rem; margin-top: 0.2rem;
  font-size: 0.82rem; line-height: 1.55; white-space: pre-wrap; overflow-wrap: anywhere; opacity: 0.86;
}

/* ---- Footer ---- */
.st-key-cg_footer { border-top: 1px solid var(--cg-line); margin-top: 2.5rem; padding-top: 1rem; }
.cg-footer { font-size: 0.8rem; opacity: 0.72; line-height: 1.6; }

@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
}
"""


def apply() -> None:
    masks = "\n".join(
        f'[class*="st-key-ico-{name}__"] {{ --cg-icon: {icons.data_uri(name)}; }}'
        for name in _BUTTON_ICONS
    )
    st.html(f"<style>{_CSS}\n{masks}</style>")
