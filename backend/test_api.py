import mongomock
import pytest
from fastapi.testclient import TestClient
from backend.main import app, db, attempts


@pytest.fixture
def service(monkeypatch):
    database = mongomock.MongoClient(tz_aware=True).test
    app.dependency_overrides[db] = lambda: database
    monkeypatch.setenv("COOKIE_SECURE", "0")
    attempts.clear()
    yield TestClient(app, headers={"X-Workspace": "editor"})
    app.dependency_overrides.clear()


def register(service, name):
    return service.post(
        "/api/auth/register",
        json={"email": name + "@example.org", "password": "long-enough-password"},
    )


def document():
    return {
        "id": "a",
        "title": "Meeting",
        "content": {"type": "doc", "content": [{"type": "paragraph"}]},
        "revision": 0,
    }


def test_auth_and_origin(service):
    assert service.get("/api/documents").status_code == 401
    assert register(service, "owner").status_code == 200
    assert (
        service.post(
            "/api/documents",
            json=document(),
            headers={"Origin": "https://other.invalid"},
        ).status_code
        == 403
    )
    assert service.delete("/api/session").status_code == 200
    assert service.get("/api/me").status_code == 401
    assert (
        service.post(
            "/api/auth/login",
            json={"email": "owner@example.org", "password": "incorrect-password"},
        ).status_code
        == 401
    )


def test_documents_revisions_and_isolation(service):
    register(service, "owner")
    saved = service.post("/api/documents", json=document()).json()
    assert saved["revision"] == 1
    saved["title"] = "Updated"
    assert service.patch("/api/documents/a", json=saved).json()["revision"] == 2
    assert service.patch("/api/documents/a", json=saved).status_code == 409
    assert service.get("/api/documents/a/versions").json()[0]["title"] == "Meeting"
    register(service, "another")
    assert service.get("/api/documents").json() == []
    assert service.patch("/api/documents/a", json=saved).status_code == 404
    assert service.get("/api/documents/a/versions").status_code == 404


def test_duplicate_and_invalid_content(service):
    register(service, "owner")
    assert service.post("/api/documents", json=document()).status_code == 201
    assert service.post("/api/documents", json=document()).status_code == 409
    assert (
        service.post("/api/documents", json={**document(), "content": {}}).status_code
        == 422
    )


def test_export_opens_in_word_parser(service):
    from io import BytesIO
    from docx import Document

    body = document()
    body["content"]["content"] = [
        {
            "type": "heading",
            "attrs": {"level": 1},
            "content": [{"type": "text", "text": "Report"}],
        },
        {
            "type": "paragraph",
            "content": [
                {"type": "text", "text": "Review", "marks": [{"type": "bold"}]}
            ],
        },
        {
            "type": "table",
            "content": [
                {
                    "type": "tableRow",
                    "content": [
                        {
                            "type": "tableCell",
                            "content": [
                                {
                                    "type": "paragraph",
                                    "content": [{"type": "text", "text": "Cell"}],
                                }
                            ],
                        }
                    ],
                }
            ],
        },
    ]
    response = service.post("/api/export/docx", json=body)
    assert response.status_code == 200
    loaded = Document(BytesIO(response.content))
    assert loaded.paragraphs[0].text == "Report"
    assert loaded.paragraphs[1].runs[0].bold
    assert loaded.tables[0].cell(0, 0).text == "Cell"


def test_shared_permissions_and_crdt(service):
    import base64
    from pycrdt import Doc, Text

    register(service, "member")
    visitor = TestClient(
        app, headers={"X-Workspace": "editor"}, cookies=service.cookies
    )
    register(service, "owner")
    saved = service.post("/api/documents", json=document()).json()
    seed = Doc({"text": Text("First")})
    initial = base64.b64encode(seed.get_update()).decode()
    assert (
        service.post(
            "/api/documents/a/live",
            json={"revision": saved["revision"], "initial": initial},
        ).status_code
        == 200
    )
    base = "/api/documents/a/access"

    def grant(role):
        assert (
            service.post(
                base, json={"email": "member@example.org", "role": role}
            ).status_code
            == 200
        )

    grant("viewer")
    assert visitor.get("/api/documents").json()[0]["role"] == "viewer"
    assert visitor.get(base).status_code == 403
    note = {"text": "Please check", "quote": "First", "start": "a", "end": "b"}
    assert visitor.post("/api/documents/a/comments", json=note).status_code == 403
    opts = {"headers": {"origin": "http://localhost:5173"}}
    with visitor.websocket_connect("/api/live/a", **opts) as sock:
        assert sock.receive_bytes()[0] == 0
        sock.send_bytes(bytes([1]) + seed.get_update())
        assert sock.receive()["type"] == "websocket.close"
    grant("commenter")
    assert visitor.post("/api/documents/a/comments", json=note).status_code == 200
    grant("editor")
    with visitor.websocket_connect("/api/live/a", **opts) as sock:
        replica = Doc()
        replica.apply_update(sock.receive_bytes()[1:])
        before = replica.get_state()
        replica.get("text", type=Text).insert(5, " draft")
        sock.send_bytes(bytes([1]) + replica.get_update(before))
        assert sock.receive_bytes() == bytes([3])
    with service.websocket_connect("/api/live/a", **opts) as sock:
        recovered = Doc()
        recovered.apply_update(sock.receive_bytes()[1:])
        assert str(recovered.get("text", type=Text)) == "First draft"
    assert service.delete(base + "/member@example.org").status_code == 200
    assert not visitor.get("/api/documents").json()


def test_pdf_export(service):
    register(service, "pdf")
    body = document()
    body["content"]["content"] = [
        {"type": "paragraph", "content": [{"type": "text", "text": "Printable page"}]},
        {"type": "manualBreak"},
        {"type": "paragraph", "content": [{"type": "text", "text": "Second page"}]},
    ]
    res = service.post("/api/export/pdf", json=body)
    assert res.status_code == 200
    assert res.content.startswith(b"%PDF-")
    import re

    assert len(re.findall(rb"/Type\s*/Page\b", res.content)) == 2


def test_history_is_trimmed_and_list_has_no_content(service):
    database = app.dependency_overrides[db]()
    register(service, "owner")
    body = document()
    body["content"]["content"] = [
        {"type": "heading", "content": [{"type": "text", "text": "Meeting"}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "First words"}]},
    ]
    saved = service.post("/api/documents", json=body).json()
    for number in range(70):
        saved["title"] = f"Save {number}"
        saved = service.patch("/api/documents/a", json=saved).json()
    versions = service.get("/api/documents/a/versions").json()
    assert 20 <= len(versions) <= 50
    assert versions[0]["title"] == "Save 68"
    assert database.audit_logs.count_documents({}) == 1
    row = service.get("/api/documents").json()[0]
    assert "content" not in row and row["excerpt"] == "First words"
    assert service.get("/api/documents/a").json()["content"] == body["content"]
    # Older documents get their preview the first time they are listed.
    database.documents.update_one({"_id": "a"}, {"$unset": {"excerpt": 1}})
    assert service.get("/api/documents").json()[0]["excerpt"] == "First words"


def test_old_versions_keep_one_for_every_ten_minutes(service):
    from backend.main import trim_history

    database = app.dependency_overrides[db]()
    for number in range(200):
        stamp = f"2026-01-01T{number // 60:02}:{number % 60:02}:00+00:00"
        database.document_revisions.insert_one(
            {"_id": str(number), "doc_id": "a", "snapshot": {"revision": number, "updated": stamp}}
        )
    trim_history(database, "a")
    left = sorted(int(r["_id"]) for r in database.document_revisions.find())
    assert left[-20:] == list(range(180, 200))
    assert left[:3] == [9, 19, 29] and len(left) == 38


def test_trash_and_delete_forever(service):
    database = app.dependency_overrides[db]()
    register(service, "owner")
    saved = service.post("/api/documents", json=document()).json()
    assert service.delete("/api/documents/a").status_code == 404
    saved["deleted"] = True
    assert service.patch("/api/documents/a", json=saved).status_code == 200
    stranger = TestClient(app, headers={"X-Workspace": "editor"})
    register(stranger, "stranger")
    assert stranger.delete("/api/documents/a").status_code == 404
    assert stranger.delete("/api/trash").json() == {"deleted": 0}
    assert service.delete("/api/documents/a").json() == {"deleted": 1}
    assert database.documents.count_documents({}) == 0
    assert database.document_revisions.count_documents({}) == 0


def test_change_password_signs_out_other_devices(service):
    register(service, "owner")
    other = TestClient(app, headers={"X-Workspace": "editor"})
    login = {"email": "owner@example.org", "password": "long-enough-password"}
    assert other.post("/api/auth/login", json=login).status_code == 200
    change = {"current": "wrong-password", "new": "a-brand-new-password"}
    assert service.post("/api/account/password", json=change).status_code == 422
    change["current"] = login["password"]
    assert service.post("/api/account/password", json=change).status_code == 200
    assert service.get("/api/me").status_code == 200
    assert other.get("/api/me").status_code == 401
    assert other.post("/api/auth/login", json=login).status_code == 401
    login["password"] = change["new"]
    assert other.post("/api/auth/login", json=login).status_code == 200


def test_limits_follow_the_visitor(service, monkeypatch):
    monkeypatch.setenv("PROXY_SECRET", "s3cret")
    guess = {"email": "x@example.org", "password": "incorrect-password"}

    def attempt(ip, secret="s3cret", email="x@example.org"):
        return service.post(
            "/api/auth/login",
            json={**guess, "email": email},
            headers={"X-Client-IP": ip, "X-Proxy-Secret": secret},
        ).status_code

    # One account: ten guesses in all, even from different addresses.
    assert [attempt(f"1.1.1.{n}") for n in range(11)] == [401] * 10 + [429]
    # One address: twenty tries, and another visitor is not affected.
    codes = [attempt("2.2.2.2", email=f"p{n}@example.org") for n in range(21)]
    assert codes == [401] * 20 + [429]
    assert attempt("3.3.3.3", email="new@example.org") == 401
    # A made-up address without the secret is ignored.
    assert attempt("9.9.9.9", secret="wrong", email="other@example.org") == 401


def test_odd_documents_are_refused_politely(service):
    register(service, "owner")
    body = document()
    body["content"]["content"] = [{"type": "heading", "attrs": {"level": "abc"}, "content": []}]
    assert service.post("/api/export/pdf", json=body).status_code == 422
    assert service.post("/api/export/docx", json=body).status_code in (200, 422)
