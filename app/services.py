import math

from flask import current_app

EARTH_RADIUS_KM = 6371.0

MIN_WEIGHT_KG = 0.1
MAX_WEIGHT_KG = 100.0
MAX_DISTANCE_KM = 100.0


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
