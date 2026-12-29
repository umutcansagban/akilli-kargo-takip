import pytest

from app.db import get_db, init_db

from conftest import SHIPMENT_FORM


def track(client, tracking_no):
    return client.get(f"/api/track/{tracking_no}").get_json()


def test_full_delivery_flow(client, auth, shipment, assign_courier):
    tracking_no = shipment["tracking_no"]
    assert track(client, tracking_no)["location"]["label"] == "Şube"

    assign_courier(shipment["id"])
    auth.login_as("courier")
    client.post(f"/shipments/{shipment['id']}/advance")
    client.post("/api/courier/location", json={"lat": 41.0, "lng": 29.01})

    data = track(client, tracking_no)
    assert data["status"] == "Dağıtımda"
    assert data["location"] == {"lat": 41.0, "lng": 29.01, "label": "Kurye konumu"}

    response = client.post(f"/shipments/{shipment['id']}/advance", follow_redirects=True)
    assert "durumu: Teslim Edildi" in response.get_data(as_text=True)
    assert tracking_no not in client.get("/courier").get_data(as_text=True)

    data = track(client, tracking_no)
    assert data["status"] == "Teslim Edildi"
    assert data["location"]["label"] == "Teslimat adresi"
    assert data["location"]["lat"] == shipment["dest_lat"]

    response = client.post(f"/shipments/{shipment['id']}/advance", follow_redirects=True)
    assert "artık değiştirilemez" in response.get_data(as_text=True)


def test_delivered_shipment_cannot_be_cancelled(client, auth, shipment, assign_courier):
    assign_courier(shipment["id"])
    auth.login_as("courier")
    client.post(f"/shipments/{shipment['id']}/advance")
    auth.logout()

    auth.login_as("customer")
    response = client.post(f"/shipments/{shipment['id']}/cancel", follow_redirects=True)
    html = response.get_data(as_text=True)
    assert "Yalnızca hazırlanma aşamasındaki" in html
    assert "Dağıtımda" in html


def test_cancelled_shipment_has_no_location(client, auth, shipment):
    auth.login_as("customer")
    client.post(f"/shipments/{shipment['id']}/cancel")
    data = track(client, shipment["tracking_no"])
    assert data["status"] == "İptal Edildi"
    assert data["location"] is None


def test_track_page_accepts_lowercase_number(client, shipment):
    response = client.get(f"/track?tracking_no={shipment['tracking_no'].lower()}")
    assert response.status_code == 200
    assert shipment["tracking_no"] in response.get_data(as_text=True)


def test_track_without_number_goes_home(client):
    response = client.get("/track?tracking_no=  ")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_track_api_lowercase_and_unknown(client, shipment):
    assert track(client, shipment["tracking_no"].lower())["status"] == "Hazırlanıyor"
    response = client.get("/api/track/TRK-0000-0000")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Gönderi bulunamadı."}


def test_quote_api_returns_distance_and_price(client, auth):
    auth.login_as("customer")
    data = client.get("/api/quote?lat=40.9909&lng=29.0303&weight=2.5").get_json()
    assert set(data) == {"distance_km", "price"}
    assert data["price"] == round(50 + 2.5 * 15 + data["distance_km"] * 2.5, 2)


@pytest.mark.parametrize("query, message", [
    ("lat=41&lng=29", "zorunludur"),
    ("lat=abc&lng=29&weight=1", "zorunludur"),
    ("lat=41&lng=29&weight=0", "Ağırlık"),
    ("lat=39.92&lng=32.85&weight=1", "en fazla 100 km"),
])
def test_quote_api_rejects_bad_query(client, auth, query, message):
    auth.login_as("customer")
    response = client.get(f"/api/quote?{query}")
    assert response.status_code == 400
    assert message in response.get_json()["error"]


@pytest.mark.parametrize("fields, message", [
    ({"sender_name": ""}, "zorunludur"),
    ({"receiver_name": "   "}, "zorunludur"),
    ({"delivery_address": ""}, "zorunludur"),
    ({"dest_lat": "abc"}, "haritadan bir teslimat noktası"),
    ({"weight_kg": "iki"}, "Ağırlık sayısal"),
    ({"weight_kg": "0"}, "Ağırlık 0.1 ile 100 kg"),
    ({"dest_lat": "39.92", "dest_lng": "32.85"}, "en fazla 100 km"),
])
def test_create_shipment_validation(client, auth, app, fields, message):
    auth.login_as("customer")
    response = client.post("/shipments/new", data=dict(SHIPMENT_FORM, **fields))
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM shipments").fetchone()[0] == 0


def test_created_shipment_price_is_saved(client, auth, shipment):
    auth.login_as("customer")
    quote = client.get(
        f"/api/quote?lat={shipment['dest_lat']}&lng={shipment['dest_lng']}"
        f"&weight={shipment['weight_kg']}"
    ).get_json()
    assert shipment["price"] == quote["price"]
    assert shipment["distance_km"] == quote["distance_km"]


def test_tracking_numbers_are_unique(create_shipment):
    numbers = {create_shipment()["tracking_no"] for _ in range(5)}
    assert len(numbers) == 5


@pytest.mark.parametrize("payload", [None, {}, {"lat": "x", "lng": 29}, {"lat": 41}])
def test_location_api_rejects_missing_values(client, auth, payload):
    auth.login_as("courier")
    response = client.post("/api/courier/location", json=payload)
    assert response.status_code == 400
    assert "sayısal olmalıdır" in response.get_json()["error"]


def test_location_api_rejects_out_of_range(client, auth):
    auth.login_as("courier")
    response = client.post("/api/courier/location", json={"lat": 91, "lng": 29})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Geçersiz konum."}


def test_route_starts_from_branch_without_location(client, auth, app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE users SET current_lat = NULL, current_lng = NULL WHERE id = 2")
        db.commit()
    auth.login_as("courier")
    route = client.get("/api/courier/route").get_json()
    assert route["start"] == {"lat": app.config["BRANCH_LAT"], "lng": app.config["BRANCH_LNG"]}
    assert route["stops"] == []


def test_route_orders_stops_by_distance(client, auth, create_shipment, assign_courier):
    far = create_shipment(dest_lat="41.20", dest_lng="29.00")
    near = create_shipment(dest_lat="41.02", dest_lng="28.98")
    for item in (far, near):
        assign_courier(item["id"])
    auth.login_as("courier")
    for item in (far, near):
        client.post(f"/shipments/{item['id']}/advance")

    stops = client.get("/api/courier/route").get_json()["stops"]
    assert [stop["id"] for stop in stops] == [near["id"], far["id"]]


def test_live_api_without_courier(client, auth, shipment, app):
    auth.login_as("customer")
    data = client.get(f"/api/shipments/{shipment['id']}/live").get_json()
    assert data["courier"] is None
    assert data["branch"] == {"lat": app.config["BRANCH_LAT"], "lng": app.config["BRANCH_LNG"]}
    assert data["destination"] == {"lat": shipment["dest_lat"], "lng": shipment["dest_lng"]}


def test_home_lists_shipments_by_role(client, auth, create_shipment, assign_courier):
    assigned = create_shipment()
    other = create_shipment(receiver_name="Ayşe Yılmaz")
    assign_courier(assigned["id"])

    auth.login_as("courier")
    html = client.get("/").get_data(as_text=True)
    assert assigned["tracking_no"] in html
    assert other["tracking_no"] not in html
    auth.logout()

    auth.login_as("admin")
    html = client.get("/").get_data(as_text=True)
    assert assigned["tracking_no"] in html
    assert other["tracking_no"] in html


def test_init_db_command(app):
    with app.app_context():
        result = app.test_cli_runner().invoke(args=["init-db"])
    assert "Veritabanı hazırlandı." in result.output


def test_init_db_does_not_duplicate_seed_data(app):
    with app.app_context():
        init_db()
        db = get_db()
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM tariff").fetchone()[0] == 1
