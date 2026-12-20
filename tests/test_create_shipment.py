from app.db import get_db

VALID_FORM = {
    "sender_name": "Kerem Engür",
    "receiver_name": "Umut Can Şağban",
    "delivery_address": "Kadıköy, İstanbul",
    "dest_lat": "40.9909",
    "dest_lng": "29.0303",
    "weight_kg": "2.5",
}


def test_create_page_requires_login(client):
    response = client.get("/shipments/new")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_create_page_forbidden_for_courier(client, auth):
    auth.login("kurye1", "kurye123")
    assert client.get("/shipments/new").status_code == 403


def test_create_page_renders_map_and_form(client, auth):
    auth.login()
    response = client.get("/shipments/new")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'id="map"' in html
    assert 'name="dest_lat"' in html
    assert "js/create_map.js" in html


def test_navbar_shows_create_link_for_customer(client, auth):
    auth.login()
    assert "Kargo Oluştur" in client.get("/").get_data(as_text=True)


def test_create_shipment_saves_and_lists(client, auth, app):
    auth.login()
    response = client.post("/shipments/new", data=VALID_FORM)
    assert response.status_code == 302

    with app.app_context():
        shipment = get_db().execute("SELECT * FROM shipments").fetchone()
    assert shipment["receiver_name"] == "Umut Can Şağban"
    assert shipment["status"] == "Hazırlanıyor"
    assert shipment["price"] > 0

    html = client.get("/").get_data(as_text=True)
    assert shipment["tracking_no"] in html


def test_create_without_map_point_keeps_form(client, auth):
    auth.login()
    form = dict(VALID_FORM, dest_lat="", dest_lng="")
    response = client.post("/shipments/new", data=form)
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "haritadan bir teslimat noktası" in html
    assert 'value="Kerem Engür"' in html
