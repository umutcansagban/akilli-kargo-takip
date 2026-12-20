import math

from flask import current_app

EARTH_RADIUS_KM = 6371.0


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
