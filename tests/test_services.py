import re
from datetime import date

import pytest

from app import services
from app.db import get_db

TARIFF = {"base_fee": 50.0, "per_kg": 15.0, "per_km": 2.5}
BRANCH = (41.0082, 28.9784)


def test_haversine_same_point_is_zero():
    assert services.haversine_km(41.0, 29.0, 41.0, 29.0) == 0


def test_haversine_istanbul_ankara():
    # Taksim ile Kızılay arası kuş uçuşu yaklaşık 350 km
    distance = services.haversine_km(41.0369, 28.9850, 39.9208, 32.8541)
    assert distance == pytest.approx(350, abs=5)


def test_haversine_is_symmetric():
    there = services.haversine_km(41.0, 29.0, 40.9, 29.2)
    back = services.haversine_km(40.9, 29.2, 41.0, 29.0)
    assert there == pytest.approx(back)


@pytest.mark.parametrize("lat, lng, expected", [
    (0, 0, True),
    (90, 180, True),
    (-90, -180, True),
    (90.1, 0, False),
    (0, -180.5, False),
])
def test_is_valid_coordinate(lat, lng, expected):
    assert services.is_valid_coordinate(lat, lng) is expected


def test_calculate_price_uses_tariff():
    # 50 + 2 kg * 15 + 10 km * 2.5
    assert services.calculate_price(2, 10, TARIFF) == 105.0


def test_calculate_price_rounds_to_two_decimals():
    assert services.calculate_price(1.333, 1.111, TARIFF) == 72.77


def test_quote_at_branch_charges_only_weight(app):
    with app.app_context():
        distance_km, price = services.quote(get_db(), *BRANCH, 1)
    assert distance_km == 0
    assert price == 65.0


def test_quote_matches_calculated_price(app):
    with app.app_context():
        distance_km, price = services.quote(get_db(), 40.9909, 29.0303, 2.5)
    assert 0 < distance_km < 10
    assert price == services.calculate_price(2.5, distance_km, TARIFF)


@pytest.mark.parametrize("weight_kg", [services.MIN_WEIGHT_KG, services.MAX_WEIGHT_KG])
def test_quote_accepts_weight_limits(app, weight_kg):
    with app.app_context():
        services.quote(get_db(), *BRANCH, weight_kg)


@pytest.mark.parametrize("lat, lng, weight_kg, message", [
    (95, 29, 1, "Geçersiz teslimat konumu"),
    (41, 200, 1, "Geçersiz teslimat konumu"),
    (41.0, 29.0, 0.05, "Ağırlık"),
    (41.0, 29.0, 100.5, "Ağırlık"),
    (39.92, 32.85, 1, "en fazla 100 km"),
])
def test_quote_rejects_invalid_input(app, lat, lng, weight_kg, message):
    with app.app_context(), pytest.raises(ValueError, match=message):
        services.quote(get_db(), lat, lng, weight_kg)


def test_status_moves_forward_until_delivered():
    assert services.next_status(services.STATUS_PREPARING) == services.STATUS_IN_TRANSIT
    assert services.next_status(services.STATUS_IN_TRANSIT) == services.STATUS_DELIVERED
    assert services.next_status(services.STATUS_DELIVERED) is None
    assert services.next_status(services.STATUS_CANCELLED) is None


@pytest.mark.parametrize("status, expected", [
    (services.STATUS_PREPARING, True),
    (services.STATUS_IN_TRANSIT, False),
    (services.STATUS_DELIVERED, False),
    (services.STATUS_CANCELLED, False),
])
def test_only_preparing_shipment_can_be_cancelled(status, expected):
    assert services.can_cancel(status) is expected


def test_tracking_no_format(app):
    with app.app_context():
        tracking_no = services.generate_tracking_no(get_db())
    assert re.fullmatch(rf"TRK-{date.today().year}-\d{{4}}", tracking_no)


def test_tracking_no_skips_existing_number(app, monkeypatch):
    year = date.today().year
    with app.app_context():
        db = get_db()
        db.execute(
            "INSERT INTO shipments (tracking_no, customer_id, sender_name, receiver_name,"
            " delivery_address, dest_lat, dest_lng, weight_kg, distance_km, price)"
            " VALUES (?, 3, 'A', 'B', 'C', 41.0, 29.0, 1, 1, 70)",
            (f"TRK-{year}-1111",),
        )
        numbers = iter([1111, 2222])
        monkeypatch.setattr(services.random, "randint", lambda a, b: next(numbers))
        assert services.generate_tracking_no(db) == f"TRK-{year}-2222"


def test_order_route_visits_nearest_stop_first():
    stops = [
        {"id": 1, "dest_lat": 41.20, "dest_lng": 29.00},
        {"id": 2, "dest_lat": 41.01, "dest_lng": 28.98},
        {"id": 3, "dest_lat": 41.10, "dest_lng": 29.00},
    ]
    route = services.order_route(*BRANCH, stops)
    assert [stop["id"] for stop in route] == [2, 3, 1]


def test_order_route_does_not_change_input():
    stops = [{"id": 1, "dest_lat": 41.2, "dest_lng": 29.0}]
    services.order_route(*BRANCH, stops)
    assert len(stops) == 1


def test_order_route_without_stops():
    assert services.order_route(*BRANCH, []) == []
