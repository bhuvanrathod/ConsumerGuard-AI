"""Conversations, history, follow-ups, ownership and failure handling."""

import json

import pytest
from sqlalchemy.exc import OperationalError

import app.retriever
from backend import crud, database
from backend import main as api_main
from backend.titles import make_title

PHONE = ("I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. "
         "The seller refuses to replace or repair it. What are my rights?")
SOFA = "I ordered a sofa for ₹18,000 and it has not been delivered after two months."


def analyse(client, headers, complaint=PHONE, **extra):
    return client.post("/api/chat/analyse", json={"complaint": complaint, **extra}, headers=headers)


def follow(client, headers, conversation_id, question="Can I request a refund?"):
    return client.post(
        "/api/chat/followup",
        json={"conversation_id": conversation_id, "followup_question": question},
        headers=headers,
    )


def history(client, headers, **params):
    return client.get("/api/conversations", headers=headers, params=params).json()


def messages(client, headers, conversation_id):
    return client.get(f"/api/conversations/{conversation_id}", headers=headers).json()["messages"]


# --- creating and restoring -------------------------------------------------

def test_complaint_creates_one_titled_conversation_with_both_messages(client, make_user):
    headers, _ = make_user()
    response = analyse(client, headers)
    assert response.status_code == 200, response.text
    listed = history(client, headers)
    assert len(listed) == 1
    assert listed[0]["title"].startswith("Smartphone online for ₹25,000")
    assert listed[0]["message_count"] == 2
    saved = messages(client, headers, response.json()["conversation_id"])
    assert [m["role"] for m in saved] == ["user", "assistant"]
    assert saved[0]["content"] == PHONE


def test_sources_are_saved_with_page_and_evidence(client, make_user):
    headers, _ = make_user()
    body = analyse(client, headers).json()
    saved = json.loads(messages(client, headers, body["conversation_id"])[1]["sources_json"])
    assert saved == body["sources"]
    passages = [p for source in saved for p in source["passages"]]
    assert sorted(p["ref"] for p in passages) == list(range(1, len(passages) + 1))
    assert all(p["excerpt"] and p["page"] for p in passages)


def test_followup_keeps_complaint_and_history_and_is_saved(client, make_user, gemini):
    headers, _ = make_user()
    conv = analyse(client, headers).json()["conversation_id"]
    assert follow(client, headers, conv, "Can I request a refund?").status_code == 200
    assert follow(client, headers, conv, "What documents should I keep?").status_code == 200
    prompt = gemini.prompts[-1]
    assert PHONE in prompt
    assert "USER: Can I request a refund?" in prompt
    assert prompt.count("FOLLOW-UP QUESTION:\nWhat documents should I keep?") == 1
    assert [m["role"] for m in messages(client, headers, conv)] == ["user", "assistant"] * 3


def test_history_survives_signing_in_again(client, make_user):
    headers, _ = make_user()
    conv = analyse(client, headers).json()["conversation_id"]
    login = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "secret123"})
    again = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert [c["id"] for c in history(client, again)] == [conv]
    assert len(messages(client, again, conv)) == 2


def test_most_recently_updated_conversation_comes_first(client, make_user):
    headers, _ = make_user()
    first = analyse(client, headers, PHONE).json()["conversation_id"]
    second = analyse(client, headers, SOFA).json()["conversation_id"]
    assert [c["id"] for c in history(client, headers)] == [second, first]
    follow(client, headers, first)
    assert [c["id"] for c in history(client, headers)] == [first, second]


# --- rename, delete, search -------------------------------------------------

def test_rename(client, make_user):
    headers, _ = make_user()
    conv = analyse(client, headers).json()["conversation_id"]
    response = client.put(f"/api/conversations/{conv}/rename", json={"title": "  Phone claim "}, headers=headers)
    assert response.json()["title"] == "Phone claim"
    assert history(client, headers)[0]["title"] == "Phone claim"
    blank = client.put(f"/api/conversations/{conv}/rename", json={"title": "   "}, headers=headers)
    assert blank.status_code == 422


def test_delete_removes_only_that_conversation(client, make_user, db):
    headers, _ = make_user()
    first = analyse(client, headers, PHONE).json()["conversation_id"]
    second = analyse(client, headers, SOFA).json()["conversation_id"]
    assert client.delete(f"/api/conversations/{first}", headers=headers).status_code == 204
    assert [c["id"] for c in history(client, headers)] == [second]
    assert {m.conversation_id for m in db.query(database.Message)} == {second}
    assert len(messages(client, headers, second)) == 2


@pytest.mark.parametrize("term,expected", [
    ("smartphone", 1), ("SOFA", 1), ("two months", 1), ("1915", 2),
    ("nothing-matches", 0), ("%", 0), ("_", 0),
])
def test_search_titles_complaints_and_messages(client, make_user, term, expected):
    headers, _ = make_user()
    analyse(client, headers, PHONE)
    analyse(client, headers, SOFA)
    assert len(history(client, headers, q=term)) == expected


def test_search_text_cannot_inject_sql(client, make_user):
    headers, _ = make_user()
    analyse(client, headers)
    assert history(client, headers, q="' OR 1=1; DROP TABLE users; --") == []
    assert len(history(client, headers)) == 1


# --- isolation --------------------------------------------------------------

def test_other_users_cannot_see_or_change_a_conversation(client, make_user, gemini):
    owner, _ = make_user()
    conv = analyse(client, owner).json()["conversation_id"]
    other, _ = make_user("ravi@example.com", "Ravi")
    calls = len(gemini.prompts)

    assert history(client, other) == []
    assert history(client, other, q="smartphone") == []
    assert client.get(f"/api/conversations/{conv}", headers=other).status_code == 404
    assert client.put(f"/api/conversations/{conv}/rename", json={"title": "x"}, headers=other).status_code == 404
    assert client.delete(f"/api/conversations/{conv}", headers=other).status_code == 404
    assert follow(client, other, conv).status_code == 404
    assert analyse(client, other, SOFA, conversation_id=conv).status_code == 404

    assert len(gemini.prompts) == calls
    assert len(messages(client, owner, conv)) == 2


def test_identical_complaints_from_two_users_stay_separate(client, make_user):
    owner, _ = make_user()
    other, _ = make_user("ravi@example.com", "Ravi")
    a = analyse(client, owner).json()["conversation_id"]
    b = analyse(client, other).json()["conversation_id"]
    assert a != b


def test_admin_cannot_read_user_conversations(client, make_user):
    owner, _ = make_user()
    conv = analyse(client, owner).json()["conversation_id"]
    admin, _ = make_user("admin@example.com", "Admin", admin=True)
    assert history(client, admin) == []
    assert client.get(f"/api/conversations/{conv}", headers=admin).status_code == 404
    for path in ("/api/admin/users", "/api/admin/stats"):
        assert "smartphone" not in client.get(path, headers=admin).text


# --- duplicates -------------------------------------------------------------

def test_double_submission_does_not_duplicate(client, make_user, gemini, db):
    headers, _ = make_user()
    first, second = analyse(client, headers).json(), analyse(client, headers).json()
    assert first["conversation_id"] == second["conversation_id"]
    assert db.query(database.Message).count() == 2
    assert len(gemini.prompts) == 1


def test_concurrent_identical_request_is_refused(client, make_user, gemini):
    headers, _ = make_user()
    seen = []
    gemini.hook = lambda: seen.append(analyse(client, headers).status_code) if not seen else None
    # The nested request runs while the first is still inside the pipeline.
    assert analyse(client, headers).status_code == 200
    assert seen == [409]
    assert len(history(client, headers)) == 1


def test_retry_after_failure_reuses_conversation_and_question(client, make_user, gemini, db):
    headers, _ = make_user()
    gemini.error = RuntimeError("503 UNAVAILABLE")
    failed = analyse(client, headers)
    assert failed.status_code == 503
    conv = failed.json()["detail"]["conversation_id"]
    assert [m["role"] for m in messages(client, headers, conv)] == ["user"]

    gemini.error = None
    assert analyse(client, headers).json()["conversation_id"] == conv
    assert [m["role"] for m in messages(client, headers, conv)] == ["user", "assistant"]

    gemini.error = RuntimeError("429 RESOURCE_EXHAUSTED")
    assert follow(client, headers, conv).status_code == 429
    gemini.error = None
    assert follow(client, headers, conv).status_code == 200
    assert [m["role"] for m in messages(client, headers, conv)] == ["user", "assistant"] * 2
    assert gemini.prompts[-1].count("Can I request a refund?") == 1
    assert db.query(database.Conversation).count() == 1


# --- errors -----------------------------------------------------------------

@pytest.mark.parametrize("complaint", ["", "   ", "too short", " " * 20, "x" * 5001])
def test_empty_or_invalid_complaint_is_rejected_without_saving(client, make_user, gemini, complaint):
    headers, _ = make_user()
    assert analyse(client, headers, complaint).status_code == 422
    assert history(client, headers) == []
    assert gemini.prompts == []


def test_empty_followup_is_rejected(client, make_user):
    headers, _ = make_user()
    conv = analyse(client, headers).json()["conversation_id"]
    assert follow(client, headers, conv, "   ").status_code == 422


def test_followup_requires_an_analysis_first(client, make_user):
    headers, _ = make_user()
    empty = client.post("/api/conversations", json={}, headers=headers).json()["id"]
    assert follow(client, headers, empty).status_code == 409


@pytest.mark.parametrize("error,status,code", [
    (RuntimeError("429 RESOURCE_EXHAUSTED. quota"), 429, "quota_exceeded"),
    (RuntimeError("429 quotaId GenerateRequestsPerDayPerProjectPerModel-FreeTier"), 429,
     "daily_quota_exceeded"),
    (RuntimeError("503 UNAVAILABLE"), 503, "ai_unavailable"),
    (RuntimeError("400 API_KEY_INVALID key=AIzaSECRET"), 503, "ai_configuration"),
    (RuntimeError("ConnectError: getaddrinfo failed"), 503, "network_error"),
    (RuntimeError("Gemini returned an empty response."), 502, "empty_response"),
    (RuntimeError("something odd at C:/secret/path"), 502, "ai_error"),
])
def test_ai_failures_give_safe_messages(client, make_user, gemini, error, status, code):
    headers, _ = make_user()
    gemini.error = error
    response = analyse(client, headers)
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code
    assert "AIzaSECRET" not in response.text and "secret/path" not in response.text


def test_retrieval_failure_is_reported(client, make_user, monkeypatch, gemini):
    headers, _ = make_user()

    def broken(*_args, **_kwargs):
        raise RuntimeError("collection missing at C:/secret")

    monkeypatch.setattr(app.retriever, "retrieve", broken)
    response = analyse(client, headers)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "retrieval_failed"
    assert "secret" not in response.text
    assert gemini.prompts == []


def test_missing_legal_context_is_told_to_the_model(client, make_user, monkeypatch, gemini):
    headers, _ = make_user()
    monkeypatch.setattr(app.retriever, "retrieve", lambda *_a, **_k: [])
    response = analyse(client, headers)
    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert "No relevant documents were retrieved" in gemini.prompts[-1]


def test_database_failure_gives_safe_message(client, make_user, monkeypatch):
    headers, _ = make_user()

    def broken(*_args, **_kwargs):
        raise OperationalError("INSERT secret", {}, Exception("disk I/O error"))

    monkeypatch.setattr(crud, "add_message", broken)
    response = analyse(client, headers)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "database_error"
    assert "secret" not in response.text


def test_conversation_deleted_during_generation_leaves_no_orphans(client, make_user, gemini, db):
    headers, _ = make_user()
    gemini.hook = lambda: client.delete(
        f"/api/conversations/{history(client, headers)[0]['id']}", headers=headers
    )
    assert analyse(client, headers).status_code == 404
    assert db.query(database.Message).count() == 0
    assert not api_main._in_flight


# --- titles -----------------------------------------------------------------

@pytest.mark.parametrize("complaint,title", [
    ("I bought a refrigerator from Flipkart. It stopped cooling.", "Refrigerator from Flipkart"),
    ("Hello, I have been charged twice for one order!", "Been charged twice for one order"),
    ("....................", "Consumer complaint"),
])
def test_titles(complaint, title):
    assert make_title(complaint) == title


def test_long_titles_are_cut_at_a_word():
    title = make_title("word " * 100)
    assert len(title) <= 57 and title.endswith("…") and " wor…" not in title
