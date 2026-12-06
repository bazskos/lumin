"""
Regisztráció, bejelentkezés és a védett végpontok hitelesítésének tesztjei.
"""
from app.models.user import User

API = "/api/v1"


def test_register_creates_user(register):
    response = register()

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "teszt@example.com"
    assert body["username"] == "teszt"
    assert "password" not in body and "hashed_password" not in body


def test_password_is_stored_as_bcrypt_hash(register, db_session):
    register(password="Titkos123")

    user = db_session.query(User).filter(User.email == "teszt@example.com").one()
    assert user.hashed_password != "Titkos123"
    assert user.hashed_password.startswith("$2")


def test_register_rejects_duplicate_email(register):
    register()
    response = register(username="masik")

    assert response.status_code == 400


def test_register_rejects_duplicate_username(register):
    register()
    response = register(email="masik@example.com")

    assert response.status_code == 400


def test_register_rejects_invalid_email(register):
    response = register(email="nem-email-cim")

    assert response.status_code == 422


def test_login_with_wrong_password_is_rejected(client, register):
    register()
    response = client.post(
        f"{API}/login/access-token",
        data={"username": "teszt@example.com", "password": "rossz-jelszo"},
    )

    assert response.status_code == 400


def test_login_works_with_email_and_with_username(client, register):
    register()

    for identifier in ("teszt@example.com", "teszt"):
        response = client.post(
            f"{API}/login/access-token",
            data={"username": identifier, "password": "Titkos123"},
        )
        assert response.status_code == 200
        assert response.json()["token_type"] == "bearer"
        assert response.json()["access_token"]


def test_protected_endpoint_requires_token(client):
    response = client.get(f"{API}/notes/")

    assert response.status_code == 401


def test_protected_endpoint_rejects_invalid_token(client):
    response = client.get(f"{API}/notes/", headers={"Authorization": "Bearer hamis-token"})

    assert response.status_code == 401


def test_users_me_returns_logged_in_user(client, auth_headers):
    response = client.get(f"{API}/users/me", headers=auth_headers())

    assert response.status_code == 200
    assert response.json()["email"] == "teszt@example.com"
