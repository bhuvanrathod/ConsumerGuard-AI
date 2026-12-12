"""
sidebar.py
----------
Left navigation: brand, New conversation, search, date-grouped history,
feature links and the account area. Streamlit makes it collapsible on desktop
and shows it as an overlay drawer on small screens.
"""

from datetime import timedelta
from html import escape

import streamlit as st

from frontend import api_client as api
from frontend.ui import components, session

_FEATURES = (
    ("assistant", "AI Complaint Assistant", "message-square"),
    ("sources", "Consumer Rights & Legal Sources", "book-open"),
    ("guidance", "Complaint Guidance", "compass"),
    ("about", "About ConsumerGuard", "info"),
)
GROUPS = ("Today", "Yesterday", "Previous 7 days", "Older")


def render(pages: dict, current: str) -> None:
    with st.sidebar:
        components.brand()

        if st.button("New conversation", type="primary", width="stretch", key="ico-square-pen__new"):
            if session.is_signed_in():
                session.new_conversation()
                st.switch_page(pages["assistant"])
            else:
                st.session_state.flash = "Sign in to start a conversation."
                st.switch_page(pages["signin"])

        if session.is_signed_in():
            _history(pages, current)

        st.divider()
        if not session.is_signed_in():
            _nav(pages, current, "home", "Home", "house")
        for key, label, icon in _FEATURES:
            _nav(pages, current, key, label, icon)

        st.divider()
        _account(pages, current)


def _nav(pages: dict, current: str, key: str, label: str, icon: str) -> None:
    state = "__active" if current == key else ""
    if st.button(label, type="tertiary", width="stretch", key=f"ico-{icon}__nav_{key}{state}"):
        st.switch_page(pages[key])


# ---------------------------------------------------------------------------
# Conversation history
# ---------------------------------------------------------------------------

def group_for(updated_at: str) -> str:
    age = (session.local_now().date() - session.to_local(updated_at).date()).days
    if age <= 0:
        return GROUPS[0]
    if age == 1:
        return GROUPS[1]
    if age <= 7:
        return GROUPS[2]
    return GROUPS[3]


def _history(pages: dict, current: str) -> None:
    search = st.text_input(
        "Search conversations", key="cg_search", placeholder="Search conversations",
        label_visibility="collapsed", max_chars=200,
    ).strip()

    result = session.check(api.list_conversations(session.token(), search))
    if not result["ok"]:
        st.caption(result["error"])
        return
    conversations = result["data"]  # already most recently updated first
    if not conversations:
        st.caption("No conversations match your search." if search
                   else "Your conversations will appear here.")
        return

    # Scrolls on its own so the account area stays reachable.
    height = "content" if len(conversations) <= 6 else 330
    with st.container(height=height, border=False, key="cg_history"):
        for group in GROUPS:
            members = [c for c in conversations if group_for(c["updated_at"]) == group]
            if members:
                components.html(f'<div class="cg-group">{group}</div>')
                for conversation in members:
                    _row(pages, current, conversation)


def _row(pages: dict, current: str, conversation: dict) -> None:
    conv_id = conversation["id"]
    active = current == "assistant" and st.session_state.active_id == conv_id
    state = "__active" if active else ""
    with st.container(horizontal=True, key=f"cg_row_{conv_id}"):
        if st.button(
            components.plain_label(conversation["title"]), type="tertiary", width="stretch",
            key=f"cg_open_{conv_id}{state}", help=components.plain_label(conversation["title"]),
        ):
            session.open_conversation(conv_id)
            st.switch_page(pages["assistant"])
        with st.popover("", key=f"ico-ellipsis__menu_{conv_id}", help="Conversation actions"):
            if st.button("Rename", key=f"ico-pencil__rename_{conv_id}", width="stretch"):
                _rename_dialog(conv_id, conversation["title"])
            if st.button("Delete", key=f"ico-trash-2__delete_{conv_id}", width="stretch"):
                _delete_dialog(conv_id, conversation["title"])


@st.dialog("Rename conversation")
def _rename_dialog(conv_id: int, title: str) -> None:
    with st.form(f"cg_rename_form_{conv_id}", border=False):
        new_title = st.text_input("Title", value=title, max_chars=255)
        saved = st.form_submit_button("Save title", type="primary")
    if saved:
        if not new_title.strip():
            st.error("Enter a title.")
            return
        result = session.check(api.rename_conversation(session.token(), conv_id, new_title.strip()))
        if result["ok"]:
            st.rerun()
        st.error(result["error"])


@st.dialog("Delete conversation")
def _delete_dialog(conv_id: int, title: str) -> None:
    components.html(
        f"<p>Delete <strong>{escape(title)}</strong> and all of its messages? "
        "This cannot be undone.</p>"
    )
    with st.container(horizontal=True):
        confirm = st.button("Delete conversation", type="primary", key="ico-trash-2__confirm")
        cancel = st.button("Cancel", key="cg_delete_cancel")
    if cancel:
        st.rerun()
    if confirm:
        result = session.check(api.delete_conversation(session.token(), conv_id))
        if result["ok"] or result["status"] == 404:
            if st.session_state.active_id == conv_id:
                session.new_conversation()
                st.query_params.clear()
            st.session_state.chat_errors.pop(conv_id, None)
            st.rerun()
        st.error(result["error"])


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------

def _account(pages: dict, current: str) -> None:
    if session.is_signed_in():
        user = st.session_state.user
        initial = escape((user["username"].strip() or "?")[0].upper())
        components.html(
            f'<div class="cg-user"><span class="cg-avatar">{initial}</span>'
            f'<div class="cg-user-text"><div class="cg-user-name">{escape(user["username"])}</div>'
            f'<div class="cg-user-mail">{escape(user["email"])}</div></div></div>'
        )
        if session.is_admin():
            _nav(pages, current, "admin", "Admin dashboard", "layout-dashboard")
        _nav(pages, current, "account", "Account & settings", "settings")

    dark = st.context.theme.type == "dark"
    label, icon, target = (
        ("Light theme", "sun", "Light") if dark else ("Dark theme", "moon", "Dark")
    )
    if st.button(label, type="tertiary", width="stretch", key=f"ico-{icon}__theme"):
        session.request_theme(target)
        st.rerun()

    if session.is_signed_in():
        if st.button("Log out", type="tertiary", width="stretch", key="ico-log-out__signout"):
            session.sign_out()
            st.switch_page(pages["home"])
    else:
        _nav(pages, current, "signin", "Sign in or register", "log-in")
