"""
assistant.py
------------
AI Complaint Assistant: submit a complaint, read the structured analysis, ask
follow-up questions and reopen saved conversations.

Requests are queued in session state and sent on the next run, with the inputs
removed from the page, so one click cannot create two requests.
"""

from html import escape

import streamlit as st

from frontend import api_client as api
from frontend.ui import components, session

MIN_CHARS = 10
EXAMPLES = (
    ("Defective phone",
     "I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. "
     "The seller refuses to replace or repair it. What are my rights?"),
    ("Refund refused",
     "I returned a pair of shoes within the return window but the online store has refused "
     "to refund my ₹4,500 for over a month. What can I do?"),
    ("Delayed delivery",
     "I paid ₹18,000 for furniture that was promised in two weeks. It has been two months, "
     "the seller keeps postponing delivery and will not return my money."),
)
FOLLOW_UPS = (
    "Can I request a refund?",
    "Can the seller refuse a replacement?",
    "What documents should I keep?",
    "How do I approach the National Consumer Helpline?",
)


def render(pages: dict) -> None:
    components.require_sign_in(pages)
    components.flash()
    _sync_url()

    pending = st.session_state.pending
    # One placeholder holds the page, so switching views removes old controls at once.
    body = st.empty()
    if st.session_state.active_id is None:
        if pending and pending["conversation_id"] is None:
            with body.container(key="cg_view_sending"):
                _send_complaint(pending)
        else:
            with body.container(key="cg_view_new"):
                _new_conversation()
    else:
        sending = bool(pending) and pending["conversation_id"] == st.session_state.active_id
        view = "sending" if sending else f"chat_{st.session_state.active_id}"
        with body.container(key=f"cg_view_{view}"):
            _conversation()


def _sync_url() -> None:
    """Keep ?c=<id> in step with the open conversation so a refresh restores it."""
    active = st.session_state.active_id
    if active is None:
        st.query_params.pop("c", None)
    elif st.query_params.get("c") != str(active):
        st.query_params["c"] = str(active)


# ---------------------------------------------------------------------------
# New conversation
# ---------------------------------------------------------------------------

def _keep_draft() -> None:
    st.session_state.draft = st.session_state.cg_complaint


def _use_example(text: str) -> None:
    st.session_state.cg_complaint = text
    st.session_state.draft = text


def _new_conversation() -> None:
    components.page_header(
        "Describe your complaint",
        "Say what you bought or booked, from whom, when, how much you paid, what went "
        "wrong and how the business responded.",
        "AI Complaint Assistant",
    )
    error = st.session_state.chat_errors.pop("new", None)
    if error:
        st.error(error)

    if "cg_complaint" not in st.session_state:
        st.session_state.cg_complaint = st.session_state.draft
    st.text_area(
        "Your complaint", key="cg_complaint", height=190, max_chars=5000,
        placeholder="Example: " + EXAMPLES[0][1], on_change=_keep_draft,
    )
    if st.button("Analyse complaint", type="primary", key="ico-arrow-right__analyse"):
        text = st.session_state.cg_complaint.strip()
        if not text:
            st.warning("Please describe your complaint before submitting.")
        elif len(text) < MIN_CHARS:
            st.warning(f"Please add more detail (at least {MIN_CHARS} characters).")
        else:
            st.session_state.draft = text
            st.session_state.pending = {"conversation_id": None, "kind": "analyse", "text": text}
            st.rerun()

    st.caption("Or start from an example and edit it:")
    with st.container(horizontal=True):
        for index, (label, text) in enumerate(EXAMPLES):
            st.button(label, key=f"cg_example_{index}", on_click=_use_example, args=(text,))
    components.note(components.DISCLAIMER)


def _send_complaint(pending: dict) -> None:
    st.session_state.pending = None  # taken once, so it can never be sent twice
    _user_message(pending["text"], "pending")
    with st.spinner("Searching the legal knowledge base and preparing your analysis…"):
        result = session.check(api.analyse_complaint(session.token(), pending["text"]))

    if result["ok"]:
        st.session_state.draft = ""
        st.session_state.pop("cg_complaint", None)
        st.session_state.active_id = result["data"]["conversation_id"]
    else:
        saved_id = result["data"].get("conversation_id") if isinstance(result["data"], dict) else None
        if saved_id:  # the complaint was saved; offer a retry inside the conversation
            st.session_state.draft = ""
            st.session_state.pop("cg_complaint", None)
            st.session_state.active_id = saved_id
            st.session_state.chat_errors[saved_id] = result["error"]
        else:
            st.session_state.chat_errors["new"] = result["error"]
    st.rerun()


# ---------------------------------------------------------------------------
# Saved conversation
# ---------------------------------------------------------------------------

def _user_message(text: str, key) -> None:
    with st.container(key=f"cg_msg_user_{key}"):
        components.html(
            f'<div class="cg-speaker">You</div><div class="cg-user-body">{escape(text)}</div>'
        )


def _queue(conversation_id: int, kind: str, text: str) -> None:
    st.session_state.chat_errors.pop(conversation_id, None)
    st.session_state.pending = {"conversation_id": conversation_id, "kind": kind, "text": text}


def _conversation() -> None:
    conv_id = st.session_state.active_id
    result = session.check(api.get_conversation(session.token(), conv_id))
    if result["status"] == 404:
        session.new_conversation()
        st.session_state.flash = "That conversation was not found."
        st.rerun()
    if not result["ok"]:
        st.error(result["error"])
        st.button("Try again", key="ico-rotate-ccw__reload")
        return

    conversation = result["data"]
    messages = conversation["messages"]
    pending = st.session_state.pending
    sending = pending if pending and pending["conversation_id"] == conv_id else None

    components.html('<div class="cg-eyebrow">AI Complaint Assistant</div>')
    st.subheader(components.plain_label(conversation["title"]), anchor=False)

    has_answer = False
    earlier_evidence: list[str] = []
    for message in messages:
        if message["role"] == "user":
            _user_message(message["content"], message["id"])
            continue
        sources = components.parse_sources(message.get("sources_json"))
        with st.container(key=f"cg_msg_assistant_{message['id']}"):
            components.html('<div class="cg-speaker">ConsumerGuard AI · generated explanation</div>')
            if not has_answer:
                components.render_analysis(message["content"], message["id"])
            else:
                st.markdown(components.safe_markdown(message["content"]))
            components.grounding_notices(message["content"], sources, earlier_evidence)
            components.render_sources(sources)
        has_answer = True
        earlier_evidence += [p.get("excerpt", "") for s in sources for p in s.get("passages", [])]

    if sending:
        _send(conv_id, sending, messages)
        return

    unanswered = bool(messages) and messages[-1]["role"] == "user"
    error = st.session_state.chat_errors.get(conv_id)
    if error:
        st.error(error)

    if unanswered or not has_answer:
        if unanswered:
            if not error:
                st.info("This message has not received a reply yet.")
            kind = "followup" if has_answer else "analyse"
            st.button(
                "Generate response", type="primary", key="ico-rotate-ccw__retry",
                on_click=_queue, args=(conv_id, kind, messages[-1]["content"]),
            )
        elif conversation.get("original_complaint"):
            st.button(
                "Analyse this complaint", type="primary", key="ico-arrow-right__saved",
                on_click=_queue, args=(conv_id, "analyse", conversation["original_complaint"]),
            )
        else:
            st.info("This conversation is empty. Start a new conversation to submit a complaint.")
    if not has_answer:
        return

    if not unanswered:
        asked = {m["content"] for m in messages if m["role"] == "user"}
        suggestions = [q for q in FOLLOW_UPS if q not in asked]
        if suggestions:
            st.caption("Suggested follow-up questions")
            with st.container(horizontal=True):
                for index, question in enumerate(suggestions):
                    st.button(
                        question, key=f"cg_suggest_{conv_id}_{index}",
                        on_click=_queue, args=(conv_id, "followup", question),
                    )

    typed = st.chat_input(
        "Ask a follow-up question about this complaint", max_chars=2000, key=f"cg_chat_{conv_id}"
    )
    components.html(f'<div class="cg-fine">{escape(components.DISCLAIMER)}</div>')
    if typed and typed.strip():
        if len(typed.strip()) < 2:
            st.warning("Please type a longer question.")
        else:
            _queue(conv_id, "followup", typed.strip())
            st.rerun()


def _send(conv_id: int, pending: dict, messages: list[dict]) -> None:
    st.session_state.pending = None  # taken once, so it can never be sent twice
    already_shown = messages and messages[-1]["role"] == "user" and messages[-1]["content"] == pending["text"]
    if not already_shown:
        _user_message(pending["text"], "pending")
    with st.spinner("Retrieving relevant provisions and preparing a reply…"):
        if pending["kind"] == "analyse":
            result = api.analyse_complaint(session.token(), pending["text"], conv_id)
        else:
            result = api.followup_question(session.token(), pending["text"], conv_id)
        session.check(result)
    if not result["ok"]:
        st.session_state.chat_errors[conv_id] = result["error"]
    st.rerun()
