"""
Administrator operations on a copy of the knowledge base.

The final test rebuilds the copy from scratch, so it takes about a minute.
"""

import pytest

from app import retriever
from backend import knowledge
from tests.cases import CPA

TEXT = ("Test circular on zebra crossing refunds. A zebra voucher holder is entitled to a "
        "refund of the zebra voucher within seven days.\n").encode()


@pytest.fixture
def admin(make_user):
    headers, _ = make_user("admin@example.com", "Admin", admin=True)
    return headers


def upload(client, admin, name="circular.txt", content=TEXT, **fields):
    data = {"document_title": "Zebra Circular", **fields}
    return client.post("/api/admin/documents", headers=admin, data=data, files={"file": (name, content)})


def documents(client, admin):
    return {d["filename"]: d for d in client.get("/api/admin/documents", headers=admin).json()}


def total(client, admin):
    return client.get("/api/admin/stats", headers=admin).json()["chroma_document_count"]


def test_statistics(client, admin, make_user):
    stats = client.get("/api/admin/stats", headers=admin).json()
    assert stats["total_users"] == 1
    assert stats["total_conversations"] == stats["total_messages"] == 0
    assert stats["chroma_document_count"] == retriever._get_collection().count() > 0


def test_catalogue_counts_match_the_index(client, admin):
    listed = documents(client, admin)
    assert CPA in listed and listed[CPA]["document_title"] == "Consumer Protection Act, 2019"
    assert sum(d["chunk_count"] for d in listed.values()) == total(client, admin)


def test_public_catalogue_needs_no_sign_in(client):
    assert client.get("/api/sources").status_code == 200


def test_upload_search_and_remove(client, admin, work_dir):
    before = total(client, admin)
    response = upload(client, admin, issuing_authority="Test Office")
    assert response.status_code == 201, response.text
    added = response.json()["chunk_count"]
    assert total(client, admin) == before + added
    assert documents(client, admin)["circular.txt"]["source_type"] == "admin_upload"

    found = client.post("/api/admin/diagnostics", headers=admin, json={"query": "zebra voucher refund", "k": 3})
    assert found.json()[0]["source"] == "circular.txt"

    removed = client.delete("/api/admin/documents/circular.txt", headers=admin)
    assert removed.json()["chunks_removed"] == added
    assert total(client, admin) == before
    assert not (work_dir / "raw" / "circular.txt").exists()
    assert (work_dir / "removed" / removed.json()["archived_as"]).read_bytes() == TEXT


def test_duplicate_upload_is_refused(client, admin, work_dir):
    assert upload(client, admin, "twice.txt").status_code == 201
    assert upload(client, admin, "twice.txt").status_code == 409
    assert upload(client, admin, CPA, (work_dir / "raw" / CPA).read_bytes()).status_code == 409
    client.delete("/api/admin/documents/twice.txt", headers=admin)


@pytest.mark.parametrize("name,content,fields,status", [
    ("virus.exe", b"MZ", {}, 415),
    ("fake.pdf", b"not a pdf", {}, 415),
    ("broken.pdf", b"%PDF-1.4 broken", {}, 422),
    ("fakehead.pdf", b"%PDF", {}, 422),
    ("binary.txt", b"\xff\xfe\x00bad", {}, 415),
    ("empty.txt", b"", {}, 400),
    ("blank.txt", b"   \n  ", {}, 422),
    ("date.txt", TEXT, {"effective_date": "tomorrow"}, 400),
    ("url.txt", TEXT, {"source_page": "javascript:alert(1)"}, 400),
    ("title.txt", TEXT, {"document_title": "  "}, 400),
])
def test_invalid_uploads_leave_nothing_behind(client, admin, work_dir, name, content, fields, status):
    before = total(client, admin)
    response = upload(client, admin, name, content, **fields)
    assert response.status_code == status, response.text
    assert total(client, admin) == before
    assert not (work_dir / "raw" / name).exists()
    assert knowledge.ingest.load_uploads_index().get(name) is None


def test_pdf_upload_is_indexed_with_page_numbers(client, admin):
    import pymupdf

    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Zebra voucher refunds are due within seven days.")
    response = upload(client, admin, "zebra.pdf", document.tobytes())
    assert response.status_code == 201, response.text
    top = client.post("/api/admin/diagnostics", headers=admin,
                      json={"query": "zebra voucher refund", "k": 1}).json()[0]
    assert (top["source"], top["page"]) == ("zebra.pdf", 1)
    assert client.delete("/api/admin/documents/zebra.pdf", headers=admin).status_code == 200


def test_upload_path_traversal_stays_inside_raw(client, admin, work_dir):
    response = upload(client, admin, "../../escape.txt")
    assert response.json()["filename"] == "escape.txt"
    assert (work_dir / "raw" / "escape.txt").exists()
    assert not (work_dir.parent / "escape.txt").exists()
    client.delete("/api/admin/documents/escape.txt", headers=admin)


def test_future_dated_upload_is_not_retrieved(client, admin):
    upload(client, admin, "future.txt", effective_date="2999-01-01")
    assert documents(client, admin)["future.txt"]["in_force"] is False
    assert all(c["source"] != "future.txt" for c in retriever.retrieve("zebra voucher refund", k=5))
    client.delete("/api/admin/documents/future.txt", headers=admin)


def test_removing_unknown_document(client, admin):
    assert client.delete("/api/admin/documents/nope.pdf", headers=admin).status_code == 404


def test_diagnostics_returns_ranked_passages(client, admin):
    result = client.post("/api/admin/diagnostics", headers=admin,
                         json={"query": "refund for defective goods", "k": 4}).json()
    assert [r["rank"] for r in result] == [1, 2, 3, 4]
    assert all(r["excerpt"] and r["distance"] > 0 for r in result)
    bad = client.post("/api/admin/diagnostics", headers=admin, json={"query": "x", "k": 99})
    assert bad.status_code == 422


def test_concurrent_knowledge_operations_are_refused(client, admin):
    with knowledge._exclusive():
        assert upload(client, admin, "busy.txt").status_code == 409


def test_reingest_backs_up_and_rebuilds(client, admin, work_dir):
    original = set(documents(client, admin))
    upload(client, admin, "kept.txt")
    before = total(client, admin)
    response = client.post("/api/admin/reingest", headers=admin)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "success", body["output"]
    assert (work_dir / body["backup"] / "chroma.sqlite3").exists()
    listed = documents(client, admin)
    # Every file in raw/ is indexed, and upload metadata survives the rebuild.
    files = {p.name for p in (work_dir / "raw").iterdir() if p.suffix in (".pdf", ".txt")}
    assert set(listed) == files
    assert listed["kept.txt"]["document_title"] == "Zebra Circular"
    assert total(client, admin) >= before
    # The assistant can search the rebuilt collection without a restart.
    assert retriever.retrieve("refund", k=3)
    # Put the shared test copy back to its original set of documents.
    for name in set(listed) - original:
        assert client.delete(f"/api/admin/documents/{name}", headers=admin).status_code == 200
    assert set(documents(client, admin)) == original
