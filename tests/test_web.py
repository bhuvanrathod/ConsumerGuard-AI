"""
Website support in the backend: cookie sign-in, cross-site protection, admin
login, page serving, security headers, grounding notices and draft downloads.
"""

import io
import re
from pathlib import Path

import pymupdf
import pytest
from docx import Document

from backend import web
from tests.test_conversations import PHONE

WEB = {"X-Requested-With": "ConsumerGuard"}
ACCOUNT = {"email": "asha@example.com", "username": "Asha", "password": "secret123"}
LOGIN = {"email": ACCOUNT["email"], "password": ACCOUNT["password"]}


def sign_up(client):
    return client.post("/api/auth/register", json=ACCOUNT, headers=WEB)


# --- cookie sign-in ---------------------------------------------------------

@pytest.mark.parametrize("path", ["/api/auth/register", "/api/auth/login"])
def test_website_gets_a_protected_cookie(client, path):
    if path.endswith("login"):
        client.post("/api/auth/register", json=ACCOUNT)
    response = client.post(path, json=ACCOUNT, headers=WEB)
    cookie = response.headers["set-cookie"].lower()
    for flag in ("cg_token=", "httponly", "samesite=strict", "path=/api", "max-age=86400"):
        assert flag in cookie


def test_other_clients_get_no_cookie(client):
    assert "set-cookie" not in client.post("/api/auth/register", json=ACCOUNT).headers


def test_cookie_signs_in_and_session_reports_the_user(client):
    assert client.get("/api/auth/session").json() == {"user": None}
    sign_up(client)
    user = client.get("/api/auth/session").json()["user"]
    assert user["email"] == ACCOUNT["email"] and "hashed_password" not in user
    assert client.get("/api/conversations").status_code == 200


def test_cross_site_write_with_cookie_is_refused(client):
    sign_up(client)
    assert client.post("/api/conversations", json={}).status_code == 403
    assert client.post("/api/chat/analyse", json={"complaint": PHONE}).status_code == 403
    assert client.post("/api/auth/logout").status_code == 403
    assert client.get("/api/conversations").json() == []
    assert client.post("/api/conversations", json={}, headers=WEB).status_code == 201


def test_logout_clears_the_cookie(client):
    sign_up(client)
    assert client.post("/api/auth/logout", headers=WEB).status_code == 204
    assert client.get("/api/auth/session").json() == {"user": None}
    assert client.get("/api/conversations").status_code == 401


def test_bad_cookie_is_not_signed_in(client):
    client.cookies.set("cg_token", "not-a-token", path="/api")
    assert client.get("/api/auth/session").json() == {"user": None}


# --- administrator login ----------------------------------------------------

def test_admin_login_accepts_only_administrators(client, make_user):
    make_user("admin@example.com", "Admin", admin=True)
    client.post("/api/auth/register", json=ACCOUNT)

    refused = client.post("/api/auth/admin-login", json=LOGIN, headers=WEB)
    assert refused.status_code == 403 and "set-cookie" not in refused.headers
    assert client.get("/api/auth/session").json() == {"user": None}

    wrong = client.post("/api/auth/admin-login", headers=WEB,
                        json={"email": "admin@example.com", "password": "nope-nope"})
    assert wrong.status_code == 401

    ok = client.post("/api/auth/admin-login", headers=WEB,
                     json={"email": "admin@example.com", "password": "secret123"})
    assert ok.status_code == 200 and ok.json()["is_admin"] is True
    assert client.get("/api/admin/users").status_code == 200


def test_admin_login_does_not_reveal_accounts_without_the_password(client):
    client.post("/api/auth/register", json=ACCOUNT)
    for email in (ACCOUNT["email"], "nobody@example.com"):
        response = client.post("/api/auth/admin-login", json={"email": email, "password": "wrong-one"})
        assert (response.status_code, response.json()["detail"]) == (401, "Invalid email or password")


# --- pages and assets -------------------------------------------------------

@pytest.mark.parametrize("path", sorted(web.PAGES))
def test_every_page_address_serves_the_site(client, path):
    response = client.get(f"/{path}")
    assert response.status_code == 200
    assert 'id="root"' in response.text
    assert "script-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-frame-options"] == "DENY"


def test_unknown_page_is_404_but_still_shows_the_site(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404 and 'id="root"' in response.text


@pytest.mark.parametrize("path", ["/api/unknown", "/api", "/assets/missing.js"])
def test_unknown_api_and_asset_addresses_are_not_pages(client, path):
    response = client.get(path)
    assert response.status_code == 404 and "<html" not in response.text


def _page_assets(client) -> list[str]:
    """Every script, style sheet and icon the page asks for."""
    return re.findall(r'(?:src|href)="(/assets/[^"]+)"', client.get("/").text)


def test_assets_have_correct_types(client):
    assets = _page_assets(client)
    types = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}
    assert {Path(a).suffix for a in assets} == set(types)
    for asset in assets:
        response = client.get(asset)
        assert response.status_code == 200, asset
        assert response.headers["content-type"].startswith(types[Path(asset).suffix])
        assert response.headers["x-content-type-options"] == "nosniff"


def test_built_site_matches_the_policy(client):
    """No inline scripts or styles, which the security policy would block."""
    page = client.get("/").text
    assert not re.search(r"<script(?![^>]*\bsrc=)", page)
    assert "<style" not in page and 'style="' not in page
    for sheet in web.WEB_DIR.glob("assets/*.css"):
        text = sheet.read_text(encoding="utf-8")
        assert "url(data:" not in text and "url(http" not in text
        for font in re.findall(r"url\((/assets/[^)]+\.woff2)\)", text):
            assert client.get(font).status_code == 200


@pytest.mark.parametrize("path", [
    "/assets/../../.env", "/assets/%2e%2e/%2e%2e/%2e%2e/.env", "/assets/..%5c..%5c..%5c.env",
])
def test_files_outside_the_site_cannot_be_read(client, path):
    assert "GEMINI_API_KEY" not in client.get(path).text


def test_source_loads_nothing_from_other_servers():
    source = web.WEB_DIR.parent
    files = [source / "index.html", *source.glob("src/**/*.*"), *source.glob("public/**/*.js")]
    assert len(files) > 20
    for file in files:
        text = file.read_text(encoding="utf-8")
        for marker in ('src="http', "url(http", "@import url", 'from "http', "dangerouslySetInnerHTML"):
            assert marker not in text, (file.name, marker)


# --- grounding notices ------------------------------------------------------

def test_saved_answers_carry_grounding_notices(client, make_user, gemini):
    gemini.answer = "## Relevant Legal Provisions\nSee Section 999. [Source 1]"
    headers, _ = make_user()
    conv = client.post("/api/chat/analyse", json={"complaint": PHONE}, headers=headers).json()
    question, answer = client.get(
        f"/api/conversations/{conv['conversation_id']}", headers=headers).json()["messages"]
    assert question["context_quality"] is None and question["unverified_references"] == []
    assert answer["context_quality"] == "ok"
    assert answer["unverified_references"] == ["Section 999"]


def test_answer_without_sources_is_marked(client, make_user, monkeypatch):
    import app.retriever

    monkeypatch.setattr(app.retriever, "retrieve", lambda *_a, **_k: [])
    headers, _ = make_user()
    conv = client.post("/api/chat/analyse", json={"complaint": PHONE}, headers=headers).json()
    messages = client.get(f"/api/conversations/{conv['conversation_id']}", headers=headers).json()["messages"]
    assert messages[1]["context_quality"] == "none"


# --- draft downloads --------------------------------------------------------

DRAFT = ("To [Seller name],\n\nI paid ₹25,000 on [date]. The phone is **defective** — please refund it.\n"
         "नमस्ते\n<b>not markup</b>\n" + "A further paragraph of detail.\n" * 120)


def export(client, headers, file_format, text=DRAFT):
    return client.post("/api/drafts/export", json={"text": text, "format": file_format}, headers=headers)


@pytest.mark.parametrize("file_format", ["txt", "docx", "pdf"])
def test_download_has_a_file_name(client, make_user, file_format):
    headers, _ = make_user()
    response = export(client, headers, file_format)
    assert response.status_code == 200
    assert response.headers["content-disposition"] == (
        f'attachment; filename="consumer-complaint-draft.{file_format}"')


def test_text_download_keeps_the_wording(client, make_user):
    headers, _ = make_user()
    text = export(client, headers, "txt").content.decode("utf-8-sig")
    assert "₹25,000" in text and "नमस्ते" in text and "<b>not markup</b>" in text
    assert "defective" in text and "**" not in text


def test_word_download_opens_with_every_line(client, make_user):
    headers, _ = make_user()
    document = Document(io.BytesIO(export(client, headers, "docx").content))
    lines = [p.text for p in document.paragraphs]
    assert lines[0] == "To [Seller name]," and "नमस्ते" in lines
    assert lines.count("A further paragraph of detail.") == 120


def test_pdf_download_is_complete_across_pages(client, make_user):
    headers, _ = make_user()
    content = export(client, headers, "pdf").content
    with pymupdf.open(stream=content, filetype="pdf") as document:
        assert len(document) >= 2
        text = "".join(page.get_text() for page in document)
    assert "₹25,000" in text and "<b>not markup</b>" in text
    assert text.count("A further paragraph of detail.") == 120
    assert len(content) < 300_000


def test_control_characters_do_not_break_word_export(client, make_user):
    headers, _ = make_user()
    assert export(client, headers, "docx", "line\x00 with \x0b controls").status_code == 200


@pytest.mark.parametrize("file_format,text", [
    ("exe", "hello"), ("pdf", "   "), ("txt", "x" * 20001),
])
def test_invalid_download_requests(client, make_user, file_format, text):
    headers, _ = make_user()
    assert export(client, headers, file_format, text).status_code == 422


def test_download_requires_sign_in(client):
    assert export(client, {}, "pdf").status_code == 401
