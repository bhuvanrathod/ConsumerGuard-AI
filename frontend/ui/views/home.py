"""
home.py
-------
Landing page.
"""

import streamlit as st

from frontend.ui import components, session


def render(pages: dict) -> None:
    components.flash()
    components.page_header(
        "Understand your rights before you file a complaint",
        "Describe a consumer dispute in plain language. ConsumerGuard AI searches Indian "
        "consumer protection documents and explains your options, showing the passages it "
        "relied on.",
        "ConsumerGuard AI",
    )
    with st.container(horizontal=True):
        if session.is_signed_in():
            if st.button("Open the assistant", type="primary", key="ico-message-square__hero"):
                st.switch_page(pages["assistant"])
        elif st.button("Sign in to get started", type="primary", key="ico-log-in__hero"):
            st.switch_page(pages["signin"])
        if st.button("Browse legal sources", key="ico-book-open__hero"):
            st.switch_page(pages["sources"])

    st.subheader("What you get", anchor=False)
    components.feature_rows([
        ("list-checks", "A structured analysis",
         "Complaint category, a summary, the rights and legal provisions that may apply, "
         "possible violations and recommended actions."),
        ("book-open", "Evidence you can check",
         "Each answer lists the documents and passages retrieved for it, with page and "
         "section where they can be determined."),
        ("message-square", "Follow-up questions",
         "Ask about refunds, replacements, documents to keep or how to escalate. The "
         "conversation is saved to your account."),
        ("pencil", "A complaint draft",
         "An editable letter with placeholders for your details."),
    ])

    st.subheader("How it works", anchor=False)
    st.markdown(
        "1. **Describe** what happened: product or service, amount, dates and the response you got.\n"
        "2. **Review** the analysis and open the sources behind it.\n"
        "3. **Act** using the checklist, draft letter and filing guidance."
    )
    components.footer(pages)
