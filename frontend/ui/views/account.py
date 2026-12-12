"""
account.py
----------
Account information and settings.
"""

import streamlit as st

from frontend import api_client as api
from frontend.ui import components, session


def render(pages: dict) -> None:
    components.require_sign_in(pages)
    components.page_header("Account and settings", eyebrow="Your account")

    refreshed = session.check(api.me(session.token()))
    if refreshed["ok"]:
        st.session_state.user = refreshed["data"]
    user = st.session_state.user

    st.subheader("Account information", anchor=False)
    with st.container(border=True):
        rows = [
            ("Name", user.get("username", "")),
            ("Email", user.get("email", "")),
            ("Account type", "Administrator" if user.get("is_admin") else "Consumer"),
        ]
        if user.get("created_at"):
            rows.append(("Member since", session.to_local(user["created_at"]).strftime("%d %B %Y")))
        if user.get("last_login"):
            rows.append(("Last sign-in", session.to_local(user["last_login"]).strftime("%d %B %Y, %H:%M")))
        conversations = api.list_conversations(session.token())
        if conversations["ok"]:
            rows.append(("Saved conversations", str(len(conversations["data"]))))
        for label, value in rows:
            left, right = st.columns([1, 2])
            left.caption(label)
            right.text(value)

    st.subheader("Appearance", anchor=False)
    st.caption("Changing the theme reloads the page.")
    with st.container(horizontal=True):
        for name, icon, label in (
            ("Light", "sun", "Light"), ("Dark", "moon", "Dark"), ("System", "settings", "Match system"),
        ):
            if st.button(label, key=f"ico-{icon}__setting_{name}"):
                session.request_theme(name)
                st.rerun()

    st.subheader("Privacy", anchor=False)
    st.markdown(
        "Your conversations are visible only to your account. Administrators can see account "
        "details and totals, not what you wrote. To remove a conversation, use its menu in the sidebar."
    )
    if st.button("Log out", key="ico-log-out__account"):
        session.sign_out()
        st.switch_page(pages["home"])
