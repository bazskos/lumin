"""
A feltöltött PDF-ek szövegkinyerésének és az AI-kontextusba kerülésének tesztjei.
"""
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings
from app.db.schema_guard import ensure_schema
from app.models.note import Note
from app.services import ai_generator
from app.services.pdf_text import extract_pdf_text

API = "/api/v1"
PDF_SENTENCE = "A mitokondrium a sejt energiatermelo szervecskeje."
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def make_pdf(*page_texts: str) -> bytes:
    """Minimális, valódi szöveget tartalmazó PDF előállítása (oldalanként egy sor)."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>"]
    page_ids = [4 + 2 * i for i in range(len(page_texts))]
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_texts)} >>")
    objects.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for page_id, page_text in zip(page_ids, page_texts):
        stream = f"BT /F1 12 Tf 72 720 Td ({page_text}) Tj ET"
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page_id + 1} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")

    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref_position = len(pdf)
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for offset in offsets:
        pdf += f"{offset:010d} 00000 n \n".encode("latin-1")
    pdf += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_position}\n%%EOF\n".encode("latin-1")
    return pdf


def _upload(client, headers, filename, data, mime, title="Feltöltött jegyzet", content=None):
    form = {"title": title}
    if content:
        form["content"] = content
    return client.post(f"{API}/notes/", data=form, files={"file": (filename, data, mime)}, headers=headers)


def test_extracts_text_from_all_pages(tmp_path):
    path = tmp_path / "jegyzet.pdf"
    path.write_bytes(make_pdf("Elso oldal szovege.", "Masodik oldal szovege."))

    extracted = extract_pdf_text(str(path))

    assert "Elso oldal szovege." in extracted
    assert "Masodik oldal szovege." in extracted


def test_extraction_respects_length_limit(tmp_path):
    path = tmp_path / "hosszu.pdf"
    path.write_bytes(make_pdf("x" * 300))

    assert len(extract_pdf_text(str(path), max_chars=100)) == 100


def test_unreadable_pdf_returns_none(tmp_path):
    path = tmp_path / "hibas.pdf"
    path.write_bytes(b"%PDF-1.4 ez nem valodi pdf")

    assert extract_pdf_text(str(path)) is None
    assert extract_pdf_text(str(tmp_path / "nincs-ilyen.pdf")) is None


def test_uploaded_pdf_text_is_stored_with_note(client, auth_headers, db_session):
    response = _upload(client, auth_headers(), "jegyzet.pdf", make_pdf(PDF_SENTENCE), "application/pdf")

    note = db_session.query(Note).one()
    assert response.status_code == 200
    assert note.extracted_text == PDF_SENTENCE
    assert response.json()["text_extracted"] is True
    assert "extracted_text" not in response.json()  # a lista-válaszok nem hordozzák a teljes szöveget


def test_unreadable_pdf_upload_still_creates_note(client, auth_headers, db_session):
    response = _upload(client, auth_headers(), "hibas.pdf", b"%PDF-1.4 hibas", "application/pdf")

    assert response.status_code == 200
    assert response.json()["text_extracted"] is False  # a felület ebből tud figyelmeztetni
    assert db_session.query(Note).one().extracted_text is None


def test_image_upload_has_no_extracted_text(client, auth_headers, db_session):
    response = _upload(client, auth_headers(), "abra.png", PNG_BYTES, "image/png")

    assert response.status_code == 200
    assert db_session.query(Note).one().extracted_text is None


def test_generation_receives_pdf_text_as_context(client, auth_headers, monkeypatch):
    received = []

    async def fake_generate(prompt_type, content, style="general"):
        received.append(content)
        return "Vázlat"

    monkeypatch.setattr(ai_generator, "generate_from_content", fake_generate)
    headers = auth_headers()
    note_id = _upload(
        client, headers, "jegyzet.pdf", make_pdf(PDF_SENTENCE), "application/pdf", content="Sejtbiológia 3. előadás"
    ).json()["id"]

    response = client.post(f"{API}/ai/summary", json={"note_id": note_id}, headers=headers)

    assert response.status_code == 200
    assert PDF_SENTENCE in received[0]
    assert "Sejtbiológia 3. előadás" in received[0]  # a megjegyzés is megmarad


def test_chat_receives_pdf_text_as_context(client, auth_headers, monkeypatch):
    received = []

    async def fake_chat(note_title, note_content, user_message):
        received.append(note_content)
        return {"response": "A jegyzeted alapján a mitokondrium.", "is_off_topic": False}

    monkeypatch.setattr(ai_generator, "chat_with_note", fake_chat)
    headers = auth_headers()
    note_id = _upload(client, headers, "jegyzet.pdf", make_pdf(PDF_SENTENCE), "application/pdf").json()["id"]

    response = client.post(
        f"{API}/ai/chat/send", json={"note_id": note_id, "message": "Mi termeli az energiát?"}, headers=headers
    )

    assert response.status_code == 200
    assert PDF_SENTENCE in received[0]


def test_pdf_context_is_truncated_to_limit(client, auth_headers, monkeypatch):
    received = []

    async def fake_generate(prompt_type, content, style="general"):
        received.append(content)
        return "Vázlat"

    monkeypatch.setattr(ai_generator, "generate_from_content", fake_generate)
    monkeypatch.setattr(settings, "AI_CONTEXT_MAX_CHARS", 50)
    headers = auth_headers()
    note_id = _upload(client, headers, "hosszu.pdf", make_pdf("x" * 300), "application/pdf").json()["id"]

    client.post(f"{API}/ai/summary", json={"note_id": note_id}, headers=headers)

    assert "x" * 50 in received[0]
    assert "x" * 51 not in received[0]


def test_image_note_context_contains_only_the_comment(client, auth_headers, monkeypatch):
    received = []

    async def fake_generate(prompt_type, content, style="general"):
        received.append(content)
        return "Vázlat"

    monkeypatch.setattr(ai_generator, "generate_from_content", fake_generate)
    headers = auth_headers()
    note_id = _upload(client, headers, "abra.png", PNG_BYTES, "image/png", content="Odin, a skandináv főisten").json()["id"]

    client.post(f"{API}/ai/summary", json={"note_id": note_id}, headers=headers)

    assert "Odin, a skandináv főisten" in received[0]
    assert "PDF dokumentum szövege" not in received[0]


def test_schema_guard_adds_missing_column(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'regi.db').as_posix()}")
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE note (id INTEGER PRIMARY KEY, title VARCHAR)"))

    ensure_schema(engine)
    ensure_schema(engine)  # másodszor már nincs teendő

    columns = {column["name"] for column in inspect(engine).get_columns("note")}
    engine.dispose()
    assert "extracted_text" in columns
