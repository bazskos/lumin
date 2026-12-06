"""
Az AI-végpontok (gyorsítótár, sebességkorlát, chat) és a statisztika tesztjei.
A külső AI-szolgáltatást helyettesítő (mock) függvények váltják ki,
így a tesztek hálózat és API-kulcs nélkül is futnak.
"""
import json

from app.services import ai_generator

API = "/api/v1"
QUIZ_JSON = json.dumps(
    [{"question": "Mi a sejt energiatermelő szervecskéje?", "options": ["Mitokondrium", "Riboszóma"], "correct_answer": "Mitokondrium"}]
)


def _create_note(client, headers):
    response = client.post(
        f"{API}/notes/",
        data={"title": "Sejtbiológia", "content": "A mitokondrium a sejt energiatermelő szervecskéje.", "style": "general"},
        headers=headers,
    )
    return response.json()["id"]


def test_generated_content_is_cached(
    client, auth_headers, monkeypatch, reset_rate_limit
):
    calls = []

    async def fake_generate(prompt_type, content, style="general"):
        calls.append((prompt_type, content, style))
        return QUIZ_JSON

    monkeypatch.setattr(ai_generator, "generate_from_content", fake_generate)
    headers = auth_headers()
    note_id = _create_note(client, headers)

    payload = {"note_id": note_id}

    first = client.post(f"{API}/ai/quiz", json=payload, headers=headers)
    reset_rate_limit()
    second = client.post(f"{API}/ai/quiz", json=payload, headers=headers)

    assert first.status_code == 200 and second.status_code == 200
    assert first.json() == second.json() == {"result": QUIZ_JSON}
    assert len(calls) == 1  # a második kérést már az adatbázis szolgálta ki
    assert "A mitokondrium" in calls[0][1]  # a jegyzet szövege kontextusként átadásra került


def test_ai_generation_is_rate_limited(client, auth_headers, monkeypatch):
    async def fake_generate(prompt_type, content, style="general"):
        return "Vázlat"

    monkeypatch.setattr(ai_generator, "generate_from_content", fake_generate)
    headers = auth_headers()
    note_id = _create_note(client, headers)

    first = client.post(f"{API}/ai/summary", json={"note_id": note_id}, headers=headers)
    second = client.post(f"{API}/ai/summary", json={"note_id": note_id}, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 429


def test_ai_generation_for_other_users_note_is_rejected(client, auth_headers):
    owner = auth_headers()
    other = auth_headers("masik", "masik@example.com")
    note_id = _create_note(client, owner)

    response = client.post(f"{API}/ai/quiz", json={"note_id": note_id}, headers=other)

    assert response.status_code == 404


def test_chat_message_and_answer_are_saved(client, auth_headers, monkeypatch):
    async def fake_chat(note_title, note_content, user_message):
        return {"response": "A jegyzeted alapján a mitokondrium.", "is_off_topic": False}

    monkeypatch.setattr(ai_generator, "chat_with_note", fake_chat)
    headers = auth_headers()
    note_id = _create_note(client, headers)

    answer = client.post(
        f"{API}/ai/chat/send",
        json={"note_id": note_id, "message": "Mi termeli az energiát?"},
        headers=headers,
    )
    history = client.get(f"{API}/ai/chat/{note_id}/history", headers=headers)

    assert answer.status_code == 200
    assert answer.json() == {"response": "A jegyzeted alapján a mitokondrium.", "is_off_topic": False}
    assert [(m["role"], m["content"]) for m in history.json()] == [
        ("user", "Mi termeli az energiát?"),
        ("ai", "A jegyzeted alapján a mitokondrium."),
    ]


def test_off_topic_answer_is_flagged(client, auth_headers, monkeypatch):
    async def fake_chat(note_title, note_content, user_message):
        return {"response": "Ez a kérdés nem kapcsolódik a tananyaghoz.", "is_off_topic": True}

    monkeypatch.setattr(ai_generator, "chat_with_note", fake_chat)
    headers = auth_headers()
    note_id = _create_note(client, headers)

    response = client.post(
        f"{API}/ai/chat/send",
        json={"note_id": note_id, "message": "Mi a jó rántotta titka?"},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["is_off_topic"] is True


def test_chat_on_other_users_note_is_rejected(client, auth_headers):
    owner = auth_headers()
    other = auth_headers("masik", "masik@example.com")
    note_id = _create_note(client, owner)

    send = client.post(f"{API}/ai/chat/send", json={"note_id": note_id, "message": "Szia"}, headers=other)
    history = client.get(f"{API}/ai/chat/{note_id}/history", headers=other)

    assert send.status_code == 404
    assert history.status_code == 404


def test_empty_chat_message_is_rejected(client, auth_headers):
    headers = auth_headers()
    note_id = _create_note(client, headers)

    response = client.post(f"{API}/ai/chat/send", json={"note_id": note_id, "message": ""}, headers=headers)

    assert response.status_code == 422


def test_stats_reflect_saved_results(client, auth_headers):
    headers = auth_headers()
    _create_note(client, headers)

    empty = client.get(f"{API}/stats", headers=headers)
    saved = client.post(f"{API}/stats/save", json={"score": 4, "max_score": 5, "type": "Kvíz"}, headers=headers)
    stats = client.get(f"{API}/stats", headers=headers)

    assert empty.json() == {"notes_count": 1, "quizzes_count": 0, "average_score": 0}
    assert saved.status_code == 200
    assert stats.json() == {"notes_count": 1, "quizzes_count": 1, "average_score": 80}
