import math
import random
from datetime import date

from flask import current_app

EARTH_RADIUS_KM = 6371.0

MIN_WEIGHT_KG = 0.1
MAX_WEIGHT_KG = 100.0
MAX_DISTANCE_KM = 100.0

STATUS_PREPARING = "Hazırlanıyor"
STATUS_IN_TRANSIT = "Dağıtımda"
STATUS_DELIVERED = "Teslim Edildi"
STATUS_CANCELLED = "İptal Edildi"

NEXT_STATUS = {
    STATUS_PREPARING: STATUS_IN_TRANSIT,
    STATUS_IN_TRANSIT: STATUS_DELIVERED,
}


def haversine_km(lat1, lng1, lat2, lng2):
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2) ** 2 \
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def is_valid_coordinate(lat, lng):
    return -90 <= lat <= 90 and -180 <= lng <= 180


def distance_from_branch(lat, lng):
    return haversine_km(
        current_app.config["BRANCH_LAT"], current_app.config["BRANCH_LNG"], lat, lng
    )


def get_tariff(db):
    return db.execute(
        "SELECT base_fee, per_kg, per_km FROM tariff WHERE id = 1"
    ).fetchone()


def calculate_price(weight_kg, distance_km, tariff):
    price = tariff["base_fee"] \
        + weight_kg * tariff["per_kg"] \
        + distance_km * tariff["per_km"]
    return round(price, 2)


def quote(db, lat, lng, weight_kg):
    if not is_valid_coordinate(lat, lng):
        raise ValueError("Geçersiz teslimat konumu.")
    if not MIN_WEIGHT_KG <= weight_kg <= MAX_WEIGHT_KG:
        raise ValueError(
            f"Ağırlık {MIN_WEIGHT_KG:g} ile {MAX_WEIGHT_KG:g} kg arasında olmalıdır."
        )

    distance_km = round(distance_from_branch(lat, lng), 2)
    if distance_km > MAX_DISTANCE_KM:
        raise ValueError(
            f"Teslimat noktası şubeye en fazla {MAX_DISTANCE_KM:g} km uzaklıkta olabilir."
        )

    return distance_km, calculate_price(weight_kg, distance_km, get_tariff(db))


def next_status(status):
    return NEXT_STATUS.get(status)


def can_cancel(status):
    return status == STATUS_PREPARING


def generate_tracking_no(db):
    year = date.today().year
    while True:
        tracking_no = f"TRK-{year}-{random.randint(1000, 9999)}"
        exists = db.execute(
            "SELECT 1 FROM shipments WHERE tracking_no = ?", (tracking_no,)
        ).fetchone()
        if not exists:
            return tracking_no


def order_route(start_lat, start_lng, stops):
    # En yakın komşu yöntemi: her adımda bulunulan noktaya en yakın teslimata gidilir.
    remaining = list(stops)
    route = []
    lat, lng = start_lat, start_lng
    while remaining:
        nearest = min(
            remaining,
            key=lambda stop: haversine_km(lat, lng, stop["dest_lat"], stop["dest_lng"]),
        )
        remaining.remove(nearest)
        route.append(nearest)
        lat, lng = nearest["dest_lat"], nearest["dest_lng"]
    return route
