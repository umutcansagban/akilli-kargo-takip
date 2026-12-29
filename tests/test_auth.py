import pytest
from flask import session
from werkzeug.security import check_password_hash

from app.db import get_db


def test_login_success_starts_session(client, auth):
    with client:
        response = auth.login()
        assert response.status_code == 302
        assert response.headers["Location"] == "/"
        assert session["user_id"] == 3


def test_login_shows_welcome_message(client):
    response = client.post(
        "/login", data={"username": "musteri1", "password": "musteri123"},
        follow_redirects=True,
    )
    assert "Hoş geldin, musteri1." in response.get_data(as_text=True)


@pytest.mark.parametrize("username, password", [
    ("musteri1", "yanlis-sifre"),
    ("olmayan", "musteri123"),
    ("", ""),
])
def test_login_rejects_wrong_credentials(client, username, password):
    with client:
        response = client.post("/login", data={"username": username, "password": password})
        assert response.status_code == 200
        assert "Kullanıcı adı veya şifre hatalı." in response.get_data(as_text=True)
        assert "user_id" not in session


def test_failed_login_keeps_username(client):
    response = client.post("/login", data={"username": "musteri1", "password": "x"})
    assert 'value="musteri1"' in response.get_data(as_text=True)


def test_login_strips_username_spaces(client):
    response = client.post("/login", data={"username": "  musteri1 ", "password": "musteri123"})
    assert response.status_code == 302


def test_protected_page_sends_guest_to_login(client):
    response = client.get("/courier")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login?next=/courier"


def test_login_returns_to_requested_page(client):
    response = client.post(
        "/login?next=/shipments/new", data={"username": "musteri1", "password": "musteri123"}
    )
    assert response.headers["Location"] == "/shipments/new"


@pytest.mark.parametrize("target", [
    "//kotu-site.example",
    "https://kotu-site.example",
    "/\\kotu-site.example",
    "kargo",
])
def test_login_ignores_unsafe_next(client, target):
    response = client.post(
        "/login", query_string={"next": target},
        data={"username": "musteri1", "password": "musteri123"},
    )
    assert response.headers["Location"] == "/"


def test_logged_in_user_skips_login_page(client, auth):
    auth.login()
    response = client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_logout_clears_session(client, auth):
    auth.login()
    with client:
        response = auth.logout()
        assert response.status_code == 302
        assert "user_id" not in session
    assert client.get("/shipments/new").status_code == 302


def test_logout_only_accepts_post(client):
    assert client.get("/logout").status_code == 405


def test_navbar_changes_after_login(client, auth):
    assert "Giriş Yap" in client.get("/").get_data(as_text=True)
    auth.login()
    html = client.get("/").get_data(as_text=True)
    assert "Giriş Yap" not in html
    assert "musteri1" in html


def test_passwords_are_stored_hashed(app):
    with app.app_context():
        user = get_db().execute(
            "SELECT password_hash FROM users WHERE username = 'musteri1'"
        ).fetchone()
    assert user["password_hash"] != "musteri123"
    assert check_password_hash(user["password_hash"], "musteri123")


def test_deleted_user_session_is_ignored(client, auth, app):
    auth.login()
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM users WHERE username = 'musteri1'")
        db.commit()
    response = client.get("/shipments/new")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
