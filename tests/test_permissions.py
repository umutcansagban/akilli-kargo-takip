import pytest

ROLES = ("customer", "courier", "admin")

# (metot, adres, izin verilen roller)
PROTECTED = [
    ("get", "/shipments/new", ("customer",)),
    ("get", "/api/quote?lat=41&lng=29&weight=1", ("customer",)),
    ("post", "/shipments/1/cancel", ("customer",)),
    ("get", "/courier", ("courier",)),
    ("get", "/api/courier/route", ("courier",)),
    ("post", "/api/courier/location", ("courier",)),
    ("post", "/shipments/1/advance", ("courier",)),
    ("get", "/admin/", ("admin",)),
    ("get", "/admin/staff", ("admin",)),
    ("get", "/admin/tariff", ("admin",)),
    ("post", "/shipments/1/assign", ("admin",)),
    ("get", "/shipments/1", ROLES),
    ("get", "/api/shipments/1/live", ROLES),
]

FORBIDDEN = [
    (method, url, role)
    for method, url, allowed in PROTECTED
    for role in ROLES
    if role not in allowed
]

ALLOWED_PAGES = [
    (url, role)
    for method, url, allowed in PROTECTED
    for role in allowed
    if method == "get" and "/1" not in url
]


@pytest.mark.parametrize("method, url, allowed", PROTECTED)
def test_guest_is_sent_to_login(client, method, url, allowed):
    response = getattr(client, method)(url)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize("method, url, role", FORBIDDEN)
def test_other_roles_get_forbidden(client, auth, method, url, role):
    auth.login_as(role)
    assert getattr(client, method)(url).status_code == 403


@pytest.mark.parametrize("url, role", ALLOWED_PAGES)
def test_allowed_role_can_open_page(client, auth, url, role):
    auth.login_as(role)
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", ["/", "/login", "/track?tracking_no=TRK-0000-0000"])
def test_public_pages_open_for_guest(client, url):
    assert client.get(url).status_code in (200, 302)
    assert client.get(url, follow_redirects=True).status_code == 200


@pytest.fixture
def other_customer(add_user):
    add_user("musteri2", "musteri456", "customer")
    return ("musteri2", "musteri456")


def test_customer_cannot_see_other_customers_shipment(client, auth, shipment, other_customer):
    auth.login(*other_customer)
    assert client.get(f"/shipments/{shipment['id']}").status_code == 403
    assert client.get(f"/api/shipments/{shipment['id']}/live").status_code == 403
    assert shipment["tracking_no"] not in client.get("/").get_data(as_text=True)


def test_customer_cannot_cancel_other_customers_shipment(
        client, auth, shipment, other_customer):
    auth.login(*other_customer)
    assert client.post(f"/shipments/{shipment['id']}/cancel").status_code == 403

    auth.logout()
    auth.login_as("customer")
    assert "Hazırlanıyor" in client.get("/").get_data(as_text=True)


def test_courier_cannot_advance_unassigned_shipment(client, auth, shipment):
    auth.login_as("courier")
    assert client.post(f"/shipments/{shipment['id']}/advance").status_code == 403


def test_other_courier_cannot_follow_assigned_shipment(
        client, auth, shipment, assign_courier, add_user):
    assign_courier(shipment["id"])
    add_user("kurye2", "kurye456", "courier")
    auth.login("kurye2", "kurye456")
    assert client.get(f"/shipments/{shipment['id']}").status_code == 403
    assert client.get(f"/api/shipments/{shipment['id']}/live").status_code == 403
    assert client.post(f"/shipments/{shipment['id']}/advance").status_code == 403


def test_assigned_courier_can_follow_shipment(client, auth, shipment, assign_courier):
    assign_courier(shipment["id"])
    auth.login_as("courier")
    assert client.get(f"/shipments/{shipment['id']}").status_code == 200


def test_admin_can_view_any_shipment(client, auth, shipment):
    auth.login_as("admin")
    assert client.get(f"/shipments/{shipment['id']}").status_code == 200
    assert client.get(f"/api/shipments/{shipment['id']}/live").status_code == 200


def test_missing_shipment_returns_404(client, auth):
    auth.login_as("admin")
    assert client.get("/shipments/999").status_code == 404
    assert client.post("/shipments/999/assign", data={"courier_id": 2}).status_code == 404


def test_public_track_api_hides_personal_data(client, shipment):
    data = client.get(f"/api/track/{shipment['tracking_no']}").get_json()
    assert set(data) == {"tracking_no", "status", "location"}
    assert shipment["receiver_name"] not in str(data)


@pytest.mark.parametrize("role, visible, hidden", [
    ("customer", "Kargo Oluştur", "Yönetim"),
    ("courier", "Rotam", "Kargo Oluştur"),
    ("admin", "Yönetim", "Rotam"),
])
def test_navbar_links_follow_role(client, auth, role, visible, hidden):
    auth.login_as(role)
    html = client.get("/").get_data(as_text=True)
    assert visible in html
    assert hidden not in html
