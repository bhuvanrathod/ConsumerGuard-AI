"""
about.py
--------
About ConsumerGuard AI.
"""

import streamlit as st

from frontend.ui import components


def render(pages: dict) -> None:
    components.page_header(
        "About ConsumerGuard AI",
        "An assistant that helps people understand Indian consumer protection law and "
        "prepare a complaint.",
        "About",
    )
    st.subheader("How an answer is produced", anchor=False)
    components.feature_rows([
        ("search", "1. Search",
         "Your description is converted into an embedding (all-MiniLM-L6-v2) and matched "
         "against passages stored in ChromaDB. Documents not yet in force are excluded."),
        ("file-text", "2. Assemble",
         "The closest passages are placed in a prompt that tells the model to rely only on "
         "them and to mark which source supports each statement."),
        ("message-square", "3. Explain",
         "Google's Gemini model writes the explanation. The retrieved passages are shown with it, "
         "and section references that cannot be matched to them are flagged."),
        ("database", "4. Save",
         "The conversation and its sources are stored in a local SQLite database under your account."),
    ])

    st.subheader("Limits", anchor=False)
    st.markdown(
        "- The knowledge base is a small set of documents; it does not cover every law, "
        "amendment, state rule or court decision.\n"
        "- AI explanations can be incomplete or wrong. Check them against the sources.\n"
        "- Your complaint text and recent conversation are sent to Google's Gemini API to "
        "generate answers. Leave out ID numbers, bank details and other sensitive data.\n"
        "- The assistant does not file complaints for you."
    )
    components.note(components.DISCLAIMER)
    components.footer(pages)
