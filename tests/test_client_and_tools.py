"""Interface-side API client errors and the administrator command-line tool."""

import pytest
import requests

from backend import crud, database
from frontend import api_client
from scripts import create_admin


@pytest.mark.parametrize("error,code", [
    (requests.ConnectionError("refused"), "offline"),
    (requests.Timeout("slow"), "timeout"),
])
def test_network_problems_become_messages(monkeypatch, error, code):
    def fail(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(requests, "request", fail)
    for call in (lambda: api_client.login("a@b.com", "x"),
                 lambda: api_client.list_conversations("t"),
                 lambda: api_client.analyse_complaint("t", "a long complaint text")):
        result = call()
        assert result["ok"] is False and result["code"] == code and result["error"]


def test_unreadable_reply_becomes_a_message(monkeypatch):
    response = requests.Response()
    response.status_code, response._content = 500, b"<html>oops</html>"
    monkeypatch.setattr(requests, "request", lambda *a, **k: response)
    result = api_client.me("t")
    assert result["code"] == "bad_response" and "oops" not in result["error"]


def test_validation_errors_are_readable(client, monkeypatch):
    monkeypatch.setattr(
        requests, "request",
        lambda method, url, timeout=None, **kw: _as_requests(client.request(method, url, **kw)),
    )
    result = api_client.register("someone@example.com", "A", "secret123")
    assert result["error"] == "Username: Name must be at least 2 characters"


def _as_requests(source):
    response = requests.Response()
    response.status_code, response._content = source.status_code, source.content
    return response


def _answers(monkeypatch, inputs, passwords=()):
    values, secrets_ = iter(inputs), iter(passwords)
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(values))
    monkeypatch.setattr(create_admin.getpass, "getpass", lambda _prompt="": next(secrets_))


def test_create_admin_tool_creates_account(monkeypatch, db):
    _answers(monkeypatch, ["boss@example.com", "Boss"], ["secret123", "secret123"])
    assert create_admin.main() == 0
    assert crud.get_user_by_email(db, "boss@example.com").is_admin


def test_create_admin_tool_rejects_mismatched_passwords(monkeypatch, db):
    _answers(monkeypatch, ["boss@example.com", "Boss"], ["secret123", "different"])
    assert create_admin.main() == 1
    assert db.query(database.User).count() == 0


@pytest.mark.parametrize("answer,expected", [("y", True), ("n", False)])
def test_create_admin_tool_promotes_only_on_yes(monkeypatch, db, answer, expected):
    crud.create_user(db, "boss@example.com", "Boss", "secret123")
    _answers(monkeypatch, ["boss@example.com", answer])
    create_admin.main()
    db.expire_all()
    assert crud.get_user_by_email(db, "boss@example.com").is_admin is expected
