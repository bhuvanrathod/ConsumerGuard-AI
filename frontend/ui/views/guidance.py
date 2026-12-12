"""
guidance.py
-----------
Complaint Guidance: preparing, evidencing and filing a consumer complaint.

Legal figures on this page come from documents in data/raw/:
  - Consumer Protection Act, 2019: sections 34(2), 35 and 69
  - Jurisdiction Rules, 2021: rules 3 to 5 (pecuniary limits)
  - Consumer Protection (E-Commerce) Rules, 2020: grievance officer timelines
Update this page if those documents change.
"""

import streamlit as st

from frontend.ui import components, session

_EVIDENCE = (
    ("Defective product or warranty",
     "Invoice, warranty card, photos or video of the defect, job sheets from the service centre, and your written complaints."),
    ("Refund or return refused",
     "Order and payment proof, the return or refund policy as shown when you bought, pickup receipt, and replies from the seller."),
    ("Online purchase or suspected fraud",
     "Order page and seller details, screenshots of the listing, bank or UPI transaction reference, and all chats and emails. "
     "For payment fraud also report to your bank and the police cyber crime channel promptly."),
    ("Misleading advertisement",
     "A copy or recording of the advertisement, where and when you saw it, proof of purchase, and notes of what actually happened."),
    ("Delayed or missing delivery",
     "Order confirmation with the promised date, tracking history, payment proof and your follow-up messages."),
)


def render(pages: dict) -> None:
    components.page_header(
        "Complaint guidance",
        "General steps for taking up a consumer dispute in India.",
        "Guidance",
    )

    st.subheader("1. Raise it with the business", anchor=False)
    st.markdown(
        "- Write to the seller or service provider, state the facts and the remedy you want, "
        "and keep a copy.\n"
        "- For online purchases, contact the platform's **grievance officer**. Under the "
        "E-Commerce Rules, 2020 the complaint is to be acknowledged within 48 hours and "
        "redressed within one month of receipt."
    )

    st.subheader("2. Contact the National Consumer Helpline", anchor=False)
    st.markdown(
        "Call **1915** or register at [consumerhelpline.gov.in](https://consumerhelpline.gov.in). "
        "The helpline takes up grievances with businesses before any formal case."
    )

    st.subheader("3. File before a Consumer Commission", anchor=False)
    st.markdown(
        "The commission depends on the **value of the goods or services paid as consideration** "
        "(Jurisdiction Rules, 2021):\n\n"
        "| Consideration paid | Commission |\n"
        "|---|---|\n"
        "| Up to ₹50 lakh | District Commission |\n"
        "| Above ₹50 lakh, up to ₹2 crore | State Commission |\n"
        "| Above ₹2 crore | National Commission |\n\n"
        "The figures printed in the 2019 Act itself are different; the 2021 Rules revised them."
    )
    st.markdown(
        "- A District Commission complaint may be filed where the opposite party resides or does "
        "business, where the cause of action arose, or where you reside or work (Section 34(2)).\n"
        "- The Act allows electronic filing in the prescribed manner (Section 35).\n"
        "- Complaints must ordinarily be filed **within two years** of the cause of action. A "
        "later complaint needs sufficient cause for the delay (Section 69)."
    )

    st.subheader("Evidence to keep", anchor=False)
    for title, text in _EVIDENCE:
        with st.expander(title):
            st.write(text)

    st.subheader("Writing the complaint", anchor=False)
    st.markdown(
        "1. Your name, address and contact details, and those of the opposite party.\n"
        "2. What you bought or availed, the date and the amount paid.\n"
        "3. What went wrong, in date order.\n"
        "4. What you already did and the replies you received.\n"
        "5. The relief you are asking for.\n"
        "6. A numbered list of attached documents, then your signature and date."
    )
    components.note(
        "Procedures and fees change. Confirm current requirements with the commission or the "
        "National Consumer Helpline. " + components.DISCLAIMER
    )
    if st.button("Get an analysis of your complaint", type="primary", key="ico-message-square__guide"):
        st.switch_page(pages["assistant" if session.is_signed_in() else "signin"])
    components.footer(pages)
