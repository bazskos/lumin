"""
Jegyzetek létrehozásának, fájlfeltöltésének, törlésének és a jogosultságok tesztjei.
"""
from app.core.config import settings

API = "/api/v1"
PDF_BYTES = b"%PDF-1.4 teszt"


def _create_text_note(client, headers, title="Sejtbiológia"):
    return client.post(
        f"{API}/notes/",
        data={"title": title, "content": "A mitokondrium a sejt energiatermelő szervecskéje.", "style": "general"},
        headers=headers,
    )


def test_create_and_list_text_note(client, auth_headers):
    headers = auth_headers()

    created = _create_text_note(client, headers)
    listed = client.get(f"{API}/notes/", headers=headers)

    assert created.status_code == 200
    assert created.json()["title"] == "Sejtbiológia"
    assert [note["title"] for note in listed.json()] == ["Sejtbiológia"]


def test_user_sees_only_own_notes(client, auth_headers):
    owner = auth_headers()
    other = auth_headers("masik", "masik@example.com")
    _create_text_note(client, owner)

    response = client.get(f"{API}/notes/", headers=other)

    assert response.status_code == 200
    assert response.json() == []


def test_pdf_upload_is_stored_with_unique_name(client, auth_headers, tmp_path):
    response = client.post(
        f"{API}/notes/",
        data={"title": "Feltöltött jegyzet"},
        files={"file": ("jegyzet.pdf", PDF_BYTES, "application/pdf")},
        headers=auth_headers(),
    )

    stored = list((tmp_path / "uploads").iterdir())
    assert response.status_code == 200
    assert response.json()["mime_type"] == "application/pdf"
    assert len(stored) == 1
    assert stored[0].name.endswith("_jegyzet.pdf") and stored[0].name != "jegyzet.pdf"
    assert stored[0].read_bytes() == PDF_BYTES


def test_unsupported_file_type_is_rejected(client, auth_headers):
    headers = auth_headers()

    for filename, mime in (
        ("dolgozat.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        ("csomag.zip", "application/zip"),
    ):
        response = client.post(
            f"{API}/notes/",
            data={"title": filename},
            files={"file": (filename, b"tartalom", mime)},
            headers=headers,
        )
        assert response.status_code == 400

    assert client.get(f"{API}/notes/", headers=headers).json() == []


def test_oversized_file_is_rejected_and_removed(client, auth_headers, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "BACKEND_MAX_UPLOAD_MB", 1)
    headers = auth_headers()

    response = client.post(
        f"{API}/notes/",
        data={"title": "Túl nagy"},
        files={"file": ("nagy.pdf", b"x" * (2 * 1024 * 1024), "application/pdf")},
        headers=headers,
    )

    assert response.status_code == 413
    assert list((tmp_path / "uploads").iterdir()) == []
    assert client.get(f"{API}/notes/", headers=headers).json() == []


def test_delete_note_removes_uploaded_file(client, auth_headers, tmp_path):
    headers = auth_headers()
    note_id = client.post(
        f"{API}/notes/",
        data={"title": "Törlendő"},
        files={"file": ("jegyzet.pdf", PDF_BYTES, "application/pdf")},
        headers=headers,
    ).json()["id"]

    response = client.delete(f"{API}/notes/{note_id}", headers=headers)

    assert response.status_code == 200
    assert list((tmp_path / "uploads").iterdir()) == []
    assert client.get(f"{API}/notes/", headers=headers).json() == []


def test_user_cannot_delete_other_users_note(client, auth_headers):
    owner = auth_headers()
    other = auth_headers("masik", "masik@example.com")
    note_id = _create_text_note(client, owner).json()["id"]

    response = client.delete(f"{API}/notes/{note_id}", headers=other)

    assert response.status_code == 404
    assert len(client.get(f"{API}/notes/", headers=owner).json()) == 1
