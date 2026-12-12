"""
session.py
----------
Browser-session state: sign-in persistence, the active conversation and theme.

The access token is kept in st.session_state and mirrored into a same-site
cookie so that a page refresh keeps the user signed in. The cookie is written by
a small script, so it cannot be HttpOnly (see Known limitations in README).
"""

import json
import re
from datetime import datetime, timedelta, timezone

import streamlit as st

from frontend import api_client as api

COOKIE_NAME = "cg_session"
CONVERSATION_COOKIE = "cg_conversation"  # id of the open conversation
_COOKIE_MAX_AGE = 60 * 60 * 24  # matches the 24-hour token lifetime
_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$")

# Page paths, used to store the theme choice for every page.
PAGE_PATHS = ("", "assistant", "sources", "guidance", "about", "signin", "account", "admin")

_DEFAULTS = {
    "token": None,
    "user": None,
    "active_id": None,       # conversation on screen; None = new conversation
    "draft": "",             # unsent complaint text, kept across page changes
    "pending": None,         # request waiting to be sent to the assistant
    "chat_errors": {},       # conversation id -> last error message
    "flash": None,           # one-off notice shown on the next page
    "theme_request": None,
}


def init() -> None:
    first_run = "token" not in st.session_state
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, dict) else value
    if first_run:
        # A refresh starts a new session: restore the open conversation from the URL.
        raw = st.query_params.get("c") or st.context.cookies.get(CONVERSATION_COOKIE) or ""
        if raw.isdigit():
            st.session_state.active_id = int(raw)
        st.session_state.restore_cookie = st.context.cookies.get(COOKIE_NAME)
    _restore_sign_in()


def _restore_sign_in() -> None:
    token = st.session_state.get("restore_cookie")
    if st.session_state.token or not token:
        return
    result = api.me(token)
    if result["ok"]:
        st.session_state.token = token
        st.session_state.user = result["data"]
        st.session_state.restore_cookie = None
    elif result["status"] == 401:
        st.session_state.restore_cookie = None
    # Server unreachable: keep the cookie and try again on the next run.


def is_signed_in() -> bool:
    return bool(st.session_state.token and st.session_state.user)


def is_admin() -> bool:
    return is_signed_in() and bool(st.session_state.user.get("is_admin"))


def token() -> str:
    return st.session_state.token


def sign_in(data: dict) -> None:
    previous = st.session_state.user
    st.session_state.token = data["access_token"]
    me = api.me(data["access_token"])
    st.session_state.user = me["data"] if me["ok"] else {
        "id": data["user_id"], "username": data["username"],
        "email": data["email"], "is_admin": data["is_admin"],
    }
    st.session_state.restore_cookie = None
    if previous is None or previous.get("id") != st.session_state.user.get("id"):
        _clear_workspace()


def sign_out(notice: str = "You have been signed out.") -> None:
    st.session_state.token = None
    st.session_state.user = None
    st.session_state.restore_cookie = None
    _clear_workspace()
    st.session_state.flash = notice


def _clear_workspace() -> None:
    """Remove everything that belongs to the previous account."""
    st.session_state.active_id = None
    st.session_state.draft = ""
    st.session_state.pending = None
    st.session_state.chat_errors = {}
    for key in list(st.session_state.keys()):
        if key.startswith(("cg_draft_", "cg_search", "cg_complaint")):
            del st.session_state[key]
    st.query_params.clear()


def check(result: dict) -> dict:
    """Pass an API result through, signing out when the session has expired."""
    if result["status"] == 401 and st.session_state.token:
        sign_out("Your session has expired. Please sign in again.")
        st.rerun()
    return result


def open_conversation(conversation_id) -> None:
    st.session_state.active_id = conversation_id
    st.session_state.pending = None


def new_conversation() -> None:
    """Start a blank conversation. Nothing is saved until the user submits."""
    open_conversation(None)
    st.session_state.draft = ""
    st.session_state.pop("cg_complaint", None)


def to_local(timestamp: str) -> datetime:
    """Convert a UTC timestamp from the API into the browser's local time."""
    moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if moment.tzinfo:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    # Browser convention: minutes to add to local time to get UTC.
    return moment - timedelta(minutes=st.context.timezone_offset or 0)


def local_now() -> datetime:
    return to_local(datetime.now(timezone.utc).isoformat())


# ---------------------------------------------------------------------------
# Browser-side effects
# ---------------------------------------------------------------------------

def _cookie_script(name: str, value: str, max_age: int) -> str:
    cookie = f"{name}={value}; path=/; max-age={max_age}; SameSite=Strict"
    return (
        f"document.cookie = {json.dumps(cookie)} + "
        "(location.protocol === 'https:' ? '; Secure' : '');"
    )


def sync_browser() -> None:
    """Mirror the sign-in cookie and apply a requested theme change."""
    if st.session_state.token and _TOKEN_PATTERN.match(st.session_state.token):
        value, age = st.session_state.token, _COOKIE_MAX_AGE
    elif st.session_state.get("restore_cookie"):
        value, age = None, None  # leave the cookie alone until it can be checked
    else:
        value, age = "", 0

    script = []
    if value is not None:
        script.append(_cookie_script(COOKIE_NAME, value, age))
        active = st.session_state.active_id
        open_id = str(int(active)) if value and active is not None else ""
        script.append(_cookie_script(CONVERSATION_COOKIE, open_id, age if open_id else 0))

    theme = st.session_state.theme_request
    if theme:
        st.session_state.theme_request = None
        script.append(
            f"for (const p of {json.dumps(list(PAGE_PATHS))}) "
            "localStorage.setItem('stActiveTheme-/' + p + '-v2', "
            f"JSON.stringify({json.dumps(theme)}));"
            "setTimeout(() => location.reload(), 60);"
        )

    if script:
        with st.container(key="cg_scripts"):
            st.html(f"<script>{''.join(script)}</script>", unsafe_allow_javascript=True)


def request_theme(name: str) -> None:
    """name is "Light", "Dark" or "System"."""
    st.session_state.theme_request = name
