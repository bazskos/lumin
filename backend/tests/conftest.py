"""
Közös tesztkörnyezet (pytest fixture-ök) az API-tesztekhez.

A tesztek soha nem érik el az éles adatbázist és a külső AI-szolgáltatást:
- az adatbázis egy ideiglenes SQLite fájl, amelyet minden teszt előtt újraépítünk;
- a feltöltött fájlok ideiglenes mappába kerülnek;
- az AI-hívásokat a tesztek helyettesítő (mock) függvényekkel váltják ki.
"""
import os
import tempfile
from pathlib import Path

# A beállításokat az alkalmazás importálása ELŐTT kell megadni,
# mert a Settings objektum és az adatbázis-motor importáláskor jön létre.
_TMP_DIR = Path(tempfile.mkdtemp(prefix="lumin_tests_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_DIR / 'test.db').as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["ADMIN_SECRET_KEY"] = "test-admin-secret-key"
os.environ["GROQ_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.db.base  # noqa: E402,F401  (minden modell regisztrálása)
from app.api.api_v1.endpoints import ai_routes, notes  # noqa: E402
from app.db.base_class import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402

API = "/api/v1"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Tiszta adatbázissal és üres feltöltési mappával induló tesztkliens."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(notes, "UPLOAD_DIR", tmp_path / "uploads")
    ai_routes._ai_last_call.clear()
    with TestClient(fastapi_app) as test_client:
        yield test_client
    ai_routes._ai_last_call.clear()


@pytest.fixture()
def db_session(client):
    """Közvetlen adatbázis-hozzáférés az eltárolt adatok ellenőrzéséhez."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def register(client):
    """Felhasználót regisztrál, és visszaadja a HTTP választ."""

    def _register(username="teszt", email="teszt@example.com", password="Titkos123"):
        return client.post(
            f"{API}/users/",
            json={"username": username, "email": email, "password": password},
        )

    return _register


@pytest.fixture()
def auth_headers(client, register):
    """Regisztrál és bejelentkeztet egy felhasználót, majd visszaadja a Bearer fejlécet."""

    def _auth(username="teszt", email="teszt@example.com", password="Titkos123"):
        assert register(username, email, password).status_code == 200
        response = client.post(
            f"{API}/login/access-token",
            data={"username": email, "password": password},
        )
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _auth


@pytest.fixture()
def reset_rate_limit():
    """Az AI-végpontok sebességkorlátjának nullázása két hívás között."""
    return ai_routes._ai_last_call.clear
