import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db

SHIPMENT_FORM = {
    "sender_name": "Kerem Engür",
    "receiver_name": "Umut Can Şağban",
    "delivery_address": "Kadıköy, İstanbul",
    "dest_lat": "40.9909",
    "dest_lng": "29.0303",
    "weight_kg": "2.5",
}

COURIER_ID = 2


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
    })
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


class AuthActions:
    USERS = {
        "admin": ("admin", "admin123"),
        "courier": ("kurye1", "kurye123"),
        "customer": ("musteri1", "musteri123"),
    }

    def __init__(self, client):
        self._client = client

    def login(self, username="musteri1", password="musteri123"):
        return self._client.post(
            "/login", data={"username": username, "password": password}
        )

    def login_as(self, role):
        return self.login(*self.USERS[role])

    def logout(self):
        return self._client.post("/logout")


@pytest.fixture
def auth(client):
    return AuthActions(client)


@pytest.fixture
def create_shipment(client, auth, app):
    def _create(**fields):
        auth.login_as("customer")
        client.post("/shipments/new", data=dict(SHIPMENT_FORM, **fields))
        auth.logout()
        with app.app_context():
            return dict(get_db().execute(
                "SELECT * FROM shipments ORDER BY id DESC LIMIT 1"
            ).fetchone())

    return _create


@pytest.fixture
def shipment(create_shipment):
    return create_shipment()


@pytest.fixture
def assign_courier(client, auth):
    def _assign(shipment_id, courier_id=COURIER_ID):
        auth.login_as("admin")
        client.post(f"/shipments/{shipment_id}/assign", data={"courier_id": courier_id})
        auth.logout()

    return _assign


@pytest.fixture
def add_user(app):
    def _add(username, password, role):
        with app.app_context():
            db = get_db()
            cursor = db.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), role),
            )
            db.commit()
            return cursor.lastrowid

    return _add
