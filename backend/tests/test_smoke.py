"""
Füstteszt (Smoke Test) az alkalmazás alapvető működésének ellenőrzésére.
Szakdolgozati követelmény a szoftver alapvető automatizált tesztelésének megléte.
"""
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_api_health_check():
    """
    Ellenőrzi, hogy a FastAPI alkalmazás elindul-e, és reagál-e a kérésekre.
    """
    # Szimulált GET kérés küldése a gyökér végpontra
    response = client.get("/")

    # HTTP státuszkód és JSON válasz tartalmának validálása
    assert response.status_code == 200, "Az API nem fut megfelelően."
    assert response.json() == {
        "status": "ok",
        "message": "Lumin API is running",
    }

def test_docs_availability():
    """
    Ellenőrzi, hogy az automatikusan generált Swagger UI elérhető-e.
    """
    response = client.get("/docs")
    assert response.status_code == 200, "A Swagger dokumentáció nem elérhető."