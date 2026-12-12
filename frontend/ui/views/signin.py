"""
signin.py
---------
Sign in and registration.
"""

import streamlit as st

from frontend import api_client as api
from frontend.ui import components, session


def render(pages: dict) -> None:
    components.flash()
    if session.is_signed_in():
        components.page_header("You are signed in", f"Signed in as {st.session_state.user['email']}.")
        if st.button("Open the assistant", type="primary", key="ico-message-square__open"):
            st.switch_page(pages["assistant"])
        return

    _, column, _ = st.columns([1, 3, 1])
    with column:
        components.page_header(
            "Welcome", "Sign in to submit complaints and keep your conversation history private.",
            "ConsumerGuard AI",
        )
        login_tab, register_tab = st.tabs(["Sign in", "Create account"])
        with login_tab:
            _login(pages)
        with register_tab:
            _register(pages)


def _finish(pages: dict, result: dict) -> None:
    session.sign_in(result["data"])
    st.switch_page(pages["assistant"])


def _login(pages: dict) -> None:
    with st.form("cg_login", border=False):
        email = st.text_input("Email", key="cg_login_email", autocomplete="email")
        password = st.text_input(
            "Password", type="password", key="cg_login_password", autocomplete="current-password"
        )
        submitted = st.form_submit_button(
            "Sign in", type="primary", width="stretch", key="ico-log-in__submit"
        )
    if not submitted:
        return
    if not email.strip() or not password:
        st.error("Enter your email and password.")
        return
    result = api.login(email.strip(), password)
    if result["ok"]:
        _finish(pages, result)
    st.error(result["error"])


def _register(pages: dict) -> None:
    with st.form("cg_register", border=False):
        name = st.text_input("Name", key="cg_register_name", max_chars=100, autocomplete="name")
        email = st.text_input("Email", key="cg_register_email", autocomplete="email")
        password = st.text_input(
            "Password", type="password", key="cg_register_password",
            help="At least 6 characters.", autocomplete="new-password",
        )
        repeat = st.text_input(
            "Confirm password", type="password", key="cg_register_repeat", autocomplete="new-password"
        )
        submitted = st.form_submit_button(
            "Create account", type="primary", width="stretch", key="ico-user-plus__submit"
        )
    if not submitted:
        return
    if len(name.strip()) < 2 or not email.strip():
        st.error("Enter your name (at least 2 characters) and email.")
    elif len(password) < 6:
        st.error("Use a password of at least 6 characters.")
    elif password != repeat:
        st.error("The passwords do not match.")
    else:
        result = api.register(email.strip(), name.strip(), password)
        if result["ok"]:
            _finish(pages, result)
        st.error(result["error"])
