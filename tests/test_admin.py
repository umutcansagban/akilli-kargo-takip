import pytest
from flask import template_rendered

from app.db import get_db

TARIFF_FORM = {"base_fee": "40", "per_kg": "10", "per_km": "2"}


@pytest.fixture
def rendered(app):
    templates = []

    def record(sender, template, context, **extra):
        templates.append((template.name, context))

    template_rendered.connect(record, app)
    yield templates
    template_rendered.disconnect(record, app)


@pytest.fixture
def admin(auth):
    auth.login_as("admin")
    return auth


def page_text(response):
    return response.get_data(as_text=True)


def test_dashboard_counts_shipments_by_status(client, auth, create_shipment, rendered):
    first = create_shipment()
    create_shipment(receiver_name="Ayşe Yılmaz")
    auth.login_as("customer")
    client.post(f"/shipments/{first['id']}/cancel")
    auth.logout()

    auth.login_as("admin")
    client.get("/admin/")
    name, context = rendered[-1]
    assert name == "admin/dashboard.html"
    assert context["counts"] == {
        "Hazırlanıyor": 1, "Dağıtımda": 0, "Teslim Edildi": 0, "İptal Edildi": 1,
    }


def test_dashboard_lists_shipment_with_customer_and_couriers(client, auth, shipment):
    auth.login_as("admin")
    html = client.get("/admin/").get_data(as_text=True)
    assert shipment["tracking_no"] in html
    assert "musteri1" in html
    assert 'name="courier_id"' in html
    assert "kurye1" in html


def test_dashboard_without_shipments(client, admin):
    assert "Henüz gönderi yok." in client.get("/admin/").get_data(as_text=True)


def test_assign_courier_to_shipment(client, auth, shipment, app):
    auth.login_as("admin")
    response = client.post(
        f"/shipments/{shipment['id']}/assign", data={"courier_id": 2}, follow_redirects=True
    )
    assert "kurye1 kuryesine atandı" in page_text(response)
    with app.app_context():
        row = get_db().execute(
            "SELECT courier_id FROM shipments WHERE id = ?", (shipment["id"],)
        ).fetchone()
    assert row["courier_id"] == 2


@pytest.mark.parametrize("courier_id", ["", "1", "3", "999"])
def test_assign_rejects_non_courier(client, auth, shipment, courier_id):
    auth.login_as("admin")
    response = client.post(
        f"/shipments/{shipment['id']}/assign", data={"courier_id": courier_id},
        follow_redirects=True,
    )
    assert "Geçerli bir kurye seçin." in page_text(response)


def test_assign_only_for_preparing_shipment(client, auth, shipment):
    auth.login_as("customer")
    client.post(f"/shipments/{shipment['id']}/cancel")
    auth.logout()

    auth.login_as("admin")
    response = client.post(
        f"/shipments/{shipment['id']}/assign", data={"courier_id": 2}, follow_redirects=True
    )
    assert "yalnızca hazırlanan gönderilere" in page_text(response)


def test_staff_page_lists_members(client, admin):
    html = client.get("/admin/staff").get_data(as_text=True)
    assert "kurye1" in html
    assert "musteri1" not in html


def test_create_courier_account(client, auth, app):
    auth.login_as("admin")
    response = client.post(
        "/admin/staff", data={"username": "kurye2", "password": "kurye456", "role": "courier"},
        follow_redirects=True,
    )
    assert "Kurye hesabı oluşturuldu: kurye2" in page_text(response)

    with app.app_context():
        user = get_db().execute(
            "SELECT role, current_lat, current_lng FROM users WHERE username = 'kurye2'"
        ).fetchone()
    assert user["role"] == "courier"
    assert (user["current_lat"], user["current_lng"]) == (
        app.config["BRANCH_LAT"], app.config["BRANCH_LNG"]
    )

    auth.logout()
    auth.login("kurye2", "kurye456")
    assert client.get("/courier").status_code == 200


def test_create_admin_account_has_no_location(client, admin, app):
    client.post(
        "/admin/staff", data={"username": "yonetici2", "password": "yonetici", "role": "admin"}
    )
    with app.app_context():
        user = get_db().execute(
            "SELECT role, current_lat FROM users WHERE username = 'yonetici2'"
        ).fetchone()
    assert user["role"] == "admin"
    assert user["current_lat"] is None


@pytest.mark.parametrize("form, message", [
    ({"username": "", "password": "kurye456", "role": "courier"}, "zorunludur"),
    ({"username": "kurye2", "password": "", "role": "courier"}, "zorunludur"),
    ({"username": "kurye2", "password": "12345", "role": "courier"}, "en az 6 karakter"),
    ({"username": "kurye2", "password": "kurye456", "role": "customer"}, "Geçerli bir rol"),
    ({"username": "kurye1", "password": "kurye456", "role": "courier"}, "zaten kullanılıyor"),
])
def test_create_staff_validation(client, admin, app, form, message):
    response = client.post("/admin/staff", data=form)
    assert message in page_text(response)
    with app.app_context():
        total = get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert total == 3


def test_tariff_page_shows_current_values(client, admin):
    html = client.get("/admin/tariff").get_data(as_text=True)
    assert 'value="50.00"' in html
    assert 'value="15.00"' in html
    assert 'value="2.50"' in html


def test_update_tariff_changes_new_prices(client, auth):
    auth.login_as("admin")
    response = client.post("/admin/tariff", data=TARIFF_FORM, follow_redirects=True)
    assert "Ücret tarifesi güncellendi." in page_text(response)
    assert 'value="40.00"' in page_text(response)

    auth.logout()
    auth.login_as("customer")
    quote = client.get("/api/quote?lat=41.0082&lng=28.9784&weight=1").get_json()
    assert quote["price"] == 50.0


def test_update_tariff_rounds_values(client, admin, app):
    client.post("/admin/tariff", data=dict(TARIFF_FORM, per_km="1.239"))
    with app.app_context():
        tariff = get_db().execute("SELECT per_km FROM tariff").fetchone()
    assert tariff["per_km"] == 1.24


@pytest.mark.parametrize("field, value, message", [
    ("base_fee", "abc", "Açılış ücreti sayısal olmalıdır."),
    ("per_kg", "", "Kg başına ücret sayısal olmalıdır."),
    ("per_km", "-1", "Km başına ücret 0 ile 10000 TL arasında olmalıdır."),
    ("base_fee", "10001", "0 ile 10000 TL arasında"),
    ("per_kg", "nan", "0 ile 10000 TL arasında"),
    ("per_km", "inf", "0 ile 10000 TL arasında"),
])
def test_update_tariff_validation(client, admin, app, field, value, message):
    response = client.post("/admin/tariff", data=dict(TARIFF_FORM, **{field: value}))
    assert message in page_text(response)
    with app.app_context():
        tariff = get_db().execute("SELECT base_fee, per_kg, per_km FROM tariff").fetchone()
    assert tuple(tariff) == (50.0, 15.0, 2.5)
