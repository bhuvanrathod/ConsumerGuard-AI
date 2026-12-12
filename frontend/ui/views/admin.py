"""
admin.py
--------
Administrator dashboard: statistics, document catalogue, upload and removal,
source download, re-ingestion, retrieval diagnostics and user accounts.

The backend enforces administrator access on every call; the check here only
decides what to show.
"""

import streamlit as st

from frontend import api_client as api
from frontend.ui import components, session
from frontend.ui.views import sources as sources_view


def render(pages: dict) -> None:
    components.require_sign_in(pages)
    if not session.is_admin():
        components.page_header("Administrator access required", "Your account cannot open this page.")
        st.stop()

    components.page_header("Admin dashboard", eyebrow="Administration")
    notice = st.session_state.pop("cg_admin_notice", None)
    if notice:
        st.success(notice)

    overview, documents, upload, maintenance, diagnostics, users = st.tabs(
        ["Overview", "Documents", "Upload", "Maintenance", "Retrieval diagnostics", "Users"]
    )
    with overview:
        _overview()
    with documents:
        _documents()
    with upload:
        _upload()
    with maintenance:
        _maintenance()
    with diagnostics:
        _diagnostics()
    with users:
        _users()


def _changed(message: str) -> None:
    sources_view.clear_cache()
    st.session_state.cg_admin_notice = message
    st.rerun()


def _overview() -> None:
    result = session.check(api.admin_stats(session.token()))
    if not result["ok"]:
        st.error(result["error"])
        return
    data = result["data"]
    with st.container(horizontal=True):
        st.metric("Users", data["total_users"], border=True)
        st.metric("Conversations", data["total_conversations"], border=True)
        st.metric("Messages", data["total_messages"], border=True)
        st.metric("Indexed passages", data["chroma_document_count"], border=True)
    if not data["chroma_document_count"]:
        st.error("The knowledge base is empty or unavailable. Check it under Maintenance.")
    st.caption("Only totals are shown. Administrators cannot open users' conversations.")


@st.dialog("Remove document")
def _remove_dialog(filename: str, title: str) -> None:
    st.markdown(
        f"Remove **{components.plain_label(title)}** from the knowledge base? "
        "Its file is moved to `data/removed/` and can be restored by hand."
    )
    with st.container(horizontal=True):
        confirm = st.button("Remove document", type="primary", key="ico-trash-2__remove_confirm")
        cancel = st.button("Cancel", key="cg_remove_cancel")
    if cancel:
        st.rerun()
    if confirm:
        with st.spinner("Removing…"):
            result = session.check(api.admin_delete_document(session.token(), filename))
        if result["ok"]:
            _changed(f"Removed {filename} ({result['data']['chunks_removed']} passages).")
        st.error(result["error"])


def _documents() -> None:
    result = session.check(api.admin_documents(session.token()))
    if not result["ok"]:
        st.error(result["error"])
        return
    documents = result["data"]
    st.dataframe(
        [{
            "Title": d["document_title"] or d["filename"],
            "File": d["filename"],
            "Passages": d["chunk_count"],
            "Type": d["source_type"],
            "Effective": d["effective_date"],
            "In force": d["in_force"],
        } for d in documents],
        hide_index=True, width="stretch",
    )
    if not documents:
        return
    titles = {d["filename"]: d["document_title"] or d["filename"] for d in documents}
    chosen = st.selectbox(
        "Document to remove", list(titles), index=None, key="cg_remove_choice",
        format_func=lambda name: f"{titles[name]} ({name})", placeholder="Choose a document",
    )
    if st.button("Remove selected document", disabled=chosen is None, key="ico-trash-2__remove"):
        _remove_dialog(chosen, titles[chosen])


def _upload() -> None:
    st.caption(
        "PDF or UTF-8 text, up to 20 MB. Upload only verified official or clearly attributed "
        "material: the assistant will cite it."
    )
    with st.form("cg_upload", clear_on_submit=False):
        file = st.file_uploader("Document", type=["pdf", "txt"], key="cg_upload_file")
        title = st.text_input("Document title", max_chars=300, key="cg_upload_title")
        authority = st.text_input("Issuing authority (optional)", max_chars=300, key="cg_upload_authority")
        effective = st.text_input("Effective date, YYYY-MM-DD (optional)", max_chars=10, key="cg_upload_date")
        url = st.text_input("Official source URL (optional)", max_chars=500, key="cg_upload_url")
        submitted = st.form_submit_button("Upload and index", type="primary", key="ico-upload__submit")
    if not submitted:
        return
    if file is None or not title.strip():
        st.error("Choose a file and enter its title.")
        return
    with st.spinner("Reading, embedding and indexing the document…"):
        result = session.check(api.admin_upload_document(
            session.token(), file.name, file.getvalue(), title, authority, effective, url
        ))
    if result["ok"]:
        _changed(f"Indexed {result['data']['filename']} as {result['data']['chunk_count']} passages.")
    st.error(result["error"])


def _maintenance() -> None:
    st.subheader("Re-ingest the knowledge base", anchor=False)
    st.caption(
        "Rebuilds the index from every file in data/raw/. The current index is backed up first. "
        "The assistant cannot search while this runs; it can take several minutes."
    )
    confirmed = st.checkbox("I understand the index will be rebuilt", key="cg_reingest_ok")
    if st.button("Re-ingest documents", disabled=not confirmed, key="ico-refresh-cw__reingest"):
        with st.spinner("Re-ingesting…"):
            result = session.check(api.admin_reingest(session.token()))
        if result["ok"]:
            sources_view.clear_cache()
            data = result["data"]
            if data["status"] == "success":
                st.success(f"Re-ingestion complete. Backup: data/{data['backup']}")
            else:
                st.warning("Re-ingestion finished with errors. Review the output below.")
            st.code(data["output"], language="text")
        else:
            st.error(result["error"])

    st.divider()
    st.subheader("Download official source documents", anchor=False)
    st.caption(
        "Runs scripts/fetch_sources.py against the approved list in data/source_manifest.json. "
        "Internet access is required. Re-ingest afterwards to index changes."
    )
    if st.button("Download or refresh sources", key="ico-refresh-cw__fetch"):
        with st.spinner("Downloading…"):
            result = session.check(api.admin_fetch_sources(session.token()))
        if result["ok"]:
            data = result["data"]
            (st.success if data["status"] == "success" else st.warning)(
                "Download finished." if data["status"] == "success"
                else "The download finished with errors. Review the output below."
            )
            st.code(data["output"], language="text")
        else:
            st.error(result["error"])


def _diagnostics() -> None:
    st.caption(
        "Shows the passages retrieval returns for a query, without calling Gemini. "
        "Lower distance means a closer match."
    )
    with st.form("cg_diagnostics"):
        query = st.text_input("Query", key="cg_diag_query", placeholder="e.g. refund for a defective product")
        count = st.slider("Passages", 1, 15, 5, key="cg_diag_k")
        submitted = st.form_submit_button("Run retrieval", type="primary", key="ico-search__diagnose")
    if not submitted:
        return
    if len(query.strip()) < 3:
        st.error("Enter at least 3 characters.")
        return
    with st.spinner("Searching…"):
        result = session.check(api.admin_diagnostics(session.token(), query.strip(), count))
    if not result["ok"]:
        st.error(result["error"])
        return
    if not result["data"]:
        st.info("No passages were returned.")
    for item in result["data"]:
        where = [item["source"]]
        if item.get("page"):
            where.append(f"PDF page {item['page']}")
        if item.get("section"):
            where.append(f"section/rule {item['section']}")
        label = f"{item['rank']}. distance {item['distance']:.3f} · {' · '.join(where)}"
        with st.expander(label):
            st.text(item["excerpt"])


def _users() -> None:
    result = session.check(api.admin_users(session.token()))
    if not result["ok"]:
        st.error(result["error"])
        return
    st.dataframe(
        [{
            "Name": u["username"],
            "Email": u["email"],
            "Role": "Administrator" if u["is_admin"] else "Consumer",
            "Active": u["is_active"],
            "Registered": session.to_local(u["created_at"]).strftime("%Y-%m-%d"),
        } for u in result["data"]],
        hide_index=True, width="stretch",
    )
