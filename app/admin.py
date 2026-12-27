from flask import Blueprint, render_template

from app import services
from app.auth import role_required
from app.db import get_db
from app.shipments import SHIPMENT_WITH_COURIER

bp = Blueprint("admin", __name__, url_prefix="/admin")

STATUSES = (
    services.STATUS_PREPARING,
    services.STATUS_IN_TRANSIT,
    services.STATUS_DELIVERED,
    services.STATUS_CANCELLED,
)


@bp.route("/")
@role_required("admin")
def dashboard():
    db = get_db()
    counts = dict.fromkeys(STATUSES, 0)
    for row in db.execute("SELECT status, COUNT(*) AS total FROM shipments GROUP BY status"):
        counts[row["status"]] = row["total"]

    shipments = db.execute(
        "SELECT s.*, c.username AS customer_name FROM ("
        + SHIPMENT_WITH_COURIER
        + ") s JOIN users c ON c.id = s.customer_id ORDER BY s.id DESC"
    ).fetchall()
    couriers = db.execute(
        "SELECT id, username FROM users WHERE role = 'courier' ORDER BY username"
    ).fetchall()
    return render_template(
        "admin/dashboard.html", counts=counts, shipments=shipments, couriers=couriers
    )
