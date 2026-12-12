"""
api_client.py
-------------
Thin HTTP client for the FastAPI backend.
All Streamlit pages import from here.

Every function returns {"ok", "status", "data", "error", "code"} and never
raises for network or HTTP failures.
"""

import os
from typing import Optional
from urllib.parse import quote

import requests

API_BASE = os.environ.get("CONSUMEGUARD_API_URL", "http://127.0.0.1:8000").rstrip("/")

# Generation includes retrieval plus Gemini retries.
_AI_TIMEOUT = 180


def _result(ok: bool, status: int, data, error: str = "", code: str = "") -> dict:
    return {"ok": ok, "status": status, "data": data, "error": error, "code": code}


def _error_text(detail) -> tuple[str, str, dict]:
    """Return (message, code, detail_dict) from a FastAPI error body."""
    if isinstance(detail, dict):
        return detail.get("message", "Request failed."), detail.get("code", ""), detail
    if isinstance(detail, list):  # request validation errors
        messages = []
        for item in detail:
            field = str(item.get("loc", ["input"])[-1]).replace("_", " ")
            message = item.get("msg", "is invalid").removeprefix("Value error, ")
            messages.append(f"{field.capitalize()}: {message}")
        return " ".join(messages), "validation", {}
    return str(detail or "Request failed."), "", {}


def _request(method: str, path: str, token: Optional[str] = None, timeout: int = 15, **kwargs) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    headers.update(kwargs.pop("headers", {}))
    try:
        response = requests.request(
            method, f"{API_BASE}{path}", headers=headers, timeout=timeout, **kwargs
        )
    except requests.Timeout:
        return _result(False, 0, {}, "The server took too long to respond. Please try again.", "timeout")
    except requests.RequestException:
        return _result(
            False, 0, {},
            "Cannot reach the ConsumerGuard server. Check that the backend is running.",
            "offline",
        )

    if response.status_code == 204:
        return _result(True, 204, {})
    try:
        body = response.json()
    except ValueError:
        return _result(False, response.status_code, {}, "The server sent an unreadable response.", "bad_response")

    if response.ok:
        return _result(True, response.status_code, body)

    message, code, detail = _error_text(body.get("detail") if isinstance(body, dict) else body)
    return _result(False, response.status_code, detail, message, code)


def health() -> dict:
    return _request("GET", "/api/health", timeout=3)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def register(email: str, username: str, password: str) -> dict:
    return _request("POST", "/api/auth/register", json={
        "email": email, "username": username, "password": password
    })


def login(email: str, password: str) -> dict:
    return _request("POST", "/api/auth/login", json={"email": email, "password": password})


def me(token: str) -> dict:
    return _request("GET", "/api/auth/me", token)


# ---------------------------------------------------------------------------
# Conversations
# ---------------------------------------------------------------------------

def list_conversations(token: str, search: str = "") -> dict:
    params = {"q": search} if search else None
    return _request("GET", "/api/conversations", token, params=params)


def create_conversation(token: str, title: str = "New Conversation", original_complaint: str = None) -> dict:
    body = {"title": title}
    if original_complaint:
        body["original_complaint"] = original_complaint
    return _request("POST", "/api/conversations", token, json=body)


def get_conversation(token: str, conv_id: int) -> dict:
    return _request("GET", f"/api/conversations/{conv_id}", token)


def rename_conversation(token: str, conv_id: int, new_title: str) -> dict:
    return _request("PUT", f"/api/conversations/{conv_id}/rename", token, json={"title": new_title})


def delete_conversation(token: str, conv_id: int) -> dict:
    return _request("DELETE", f"/api/conversations/{conv_id}", token)


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

def analyse_complaint(token: str, complaint: str, conversation_id: Optional[int] = None) -> dict:
    body = {"complaint": complaint}
    if conversation_id:
        body["conversation_id"] = conversation_id
    return _request("POST", "/api/chat/analyse", token, timeout=_AI_TIMEOUT, json=body)


def followup_question(token: str, followup: str, conversation_id: int) -> dict:
    return _request("POST", "/api/chat/followup", token, timeout=_AI_TIMEOUT, json={
        "followup_question": followup,
        "conversation_id": conversation_id,
    })


# ---------------------------------------------------------------------------
# Knowledge base
# ---------------------------------------------------------------------------

def sources() -> dict:
    return _request("GET", "/api/sources", timeout=60)


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

def admin_stats(token: str) -> dict:
    return _request("GET", "/api/admin/stats", token, timeout=60)


def admin_documents(token: str) -> dict:
    return _request("GET", "/api/admin/documents", token, timeout=60)


def admin_upload_document(
    token: str, filename: str, content: bytes, document_title: str,
    issuing_authority: str = "", effective_date: str = "", source_page: str = "",
) -> dict:
    return _request(
        "POST", "/api/admin/documents", token, timeout=_AI_TIMEOUT * 2,
        files={"file": (filename, content)},
        data={
            "document_title": document_title,
            "issuing_authority": issuing_authority,
            "effective_date": effective_date,
            "source_page": source_page,
        },
    )


def admin_delete_document(token: str, filename: str) -> dict:
    return _request("DELETE", f"/api/admin/documents/{quote(filename, safe='')}", token, timeout=60)


def admin_users(token: str) -> dict:
    return _request("GET", "/api/admin/users", token)


def admin_reingest(token: str) -> dict:
    return _request("POST", "/api/admin/reingest", token, timeout=600)


def admin_fetch_sources(token: str) -> dict:
    return _request("POST", "/api/admin/fetch-sources", token, timeout=240)


def admin_diagnostics(token: str, query: str, k: int = 5) -> dict:
    return _request("POST", "/api/admin/diagnostics", token, timeout=120, json={"query": query, "k": k})
