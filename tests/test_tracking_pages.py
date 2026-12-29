def test_track_page_shows_map_for_guest(client, shipment):
    response = client.get(f"/track?tracking_no={shipment['tracking_no']}")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'id="track-map"' in html
    assert "Şube" in html
    assert shipment["receiver_name"] not in html


def test_track_unknown_number_redirects_home(client):
    response = client.get("/track?tracking_no=TRK-0000-0000", follow_redirects=True)
    assert "bulunamadı" in response.get_data(as_text=True)


def test_live_page_for_owner(client, auth, shipment):
    auth.login()
    response = client.get(f"/shipments/{shipment['id']}")
    assert response.status_code == 200
    assert 'id="live-map"' in response.get_data(as_text=True)


def test_live_page_hidden_from_unassigned_courier(client, auth, shipment):
    auth.login("kurye1", "kurye123")
    assert client.get(f"/shipments/{shipment['id']}").status_code == 403


def test_courier_panel_lists_assigned_shipment(client, auth, shipment, assign_courier):
    assign_courier(shipment["id"])
    auth.login("kurye1", "kurye123")
    html = client.get("/courier").get_data(as_text=True)
    assert shipment["tracking_no"] in html
    assert "Dağıtıma Çıkar" in html


def test_courier_location_moves_live_marker(client, auth, shipment, assign_courier):
    assign_courier(shipment["id"])
    auth.login("kurye1", "kurye123")
    client.post(f"/shipments/{shipment['id']}/advance")
    client.post("/api/courier/location", json={"lat": 41.0, "lng": 29.01})

    route = client.get("/api/courier/route").get_json()
    assert route["start"] == {"lat": 41.0, "lng": 29.01}
    assert route["stops"][0]["tracking_no"] == shipment["tracking_no"]

    auth.logout()
    auth.login()
    live = client.get(f"/api/shipments/{shipment['id']}/live").get_json()
    assert live["status"] == "Dağıtımda"
    assert live["courier"]["lat"] == 41.0


def test_customer_can_cancel_from_home(client, auth, shipment):
    auth.login()
    assert "İptal Et" in client.get("/").get_data(as_text=True)
    client.post(f"/shipments/{shipment['id']}/cancel")
    assert "İptal Edildi" in client.get("/").get_data(as_text=True)
