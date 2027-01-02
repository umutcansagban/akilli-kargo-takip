import threading

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.db import get_db, init_db

ACCOUNTS = {
    "admin": ("admin", "admin123"),
    "courier": ("kurye1", "kurye123"),
    "customer": ("musteri1", "musteri123"),
}


@pytest.fixture(scope="session")
def live_app(tmp_path_factory):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path_factory.mktemp("e2e") / "e2e.db"),
    })


@pytest.fixture(scope="session")
def base_url(live_app):
    server = make_server("127.0.0.1", 0, live_app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()


@pytest.fixture(autouse=True)
def clean_db(live_app):
    with live_app.app_context():
        db = get_db()
        for table in ("shipments", "users", "tariff", "sqlite_sequence"):
            db.execute(f"DELETE FROM {table}")
        db.commit()
        init_db()


@pytest.fixture
def query(live_app):
    def _query(sql, *params):
        with live_app.app_context():
            row = get_db().execute(sql, params).fetchone()
            return dict(row) if row else None

    return _query


@pytest.fixture
def login(page):
    # Harita karoları testin konusu değil, dış sunucuya istek atılmaz.
    page.route("**/*.tile.openstreetmap.org/**", lambda route: route.abort())

    def _login(role):
        page.context.clear_cookies()
        username, password = ACCOUNTS[role]
        page.goto("/login")
        page.get_by_label("Kullanıcı Adı").fill(username)
        page.get_by_label("Şifre").fill(password)
        page.get_by_role("main").get_by_role("button", name="Giriş Yap").click()
        page.wait_for_url("**/")

    return _login


@pytest.fixture
def create_shipment(page, login, query):
    def _create():
        login("customer")
        page.goto("/shipments/new")
        page.get_by_label("Gönderici Adı").fill("Kerem Engür")
        page.get_by_label("Alıcı Adı").fill("Umut Can Şağban")
        page.get_by_label("Teslimat Adresi").fill("Kadıköy, İstanbul")
        page.get_by_label("Ağırlık (kg)").fill("2.5")
        page.locator("#map").click(position={"x": 120, "y": 120})
        with page.expect_response(
            lambda r: r.request.method == "POST" and r.url.endswith("/shipments/new")
        ) as info:
            page.get_by_role("button", name="Gönderiyi Oluştur").click()
        assert info.value.status == 302
        page.wait_for_url("**/")
        return query("SELECT * FROM shipments ORDER BY id DESC LIMIT 1")

    return _create
