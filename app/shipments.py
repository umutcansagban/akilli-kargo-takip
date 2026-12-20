from flask import (
    Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
)

from app import services
from app.db import get_db

bp = Blueprint("shipments", __name__)

SHIPMENT_WITH_COURIER = (
    "SELECT s.*, u.username AS courier_name,"
    " u.current_lat AS courier_lat, u.current_lng AS courier_lng"
    " FROM shipments s LEFT JOIN users u ON u.id = s.courier_id"
)


def get_shipment(shipment_id):
    shipment = get_db().execute(
        SHIPMENT_WITH_COURIER + " WHERE s.id = ?", (shipment_id,)
    ).fetchone()
    if shipment is None:
        abort(404)
    return shipment


def list_shipments_for(user):
    db = get_db()
    if user["role"] == "customer":
        return db.execute(
            SHIPMENT_WITH_COURIER + " WHERE s.customer_id = ? ORDER BY s.id DESC",
            (user["id"],),
        ).fetchall()
    if user["role"] == "courier":
        return db.execute(
            SHIPMENT_WITH_COURIER + " WHERE s.courier_id = ? ORDER BY s.id DESC",
            (user["id"],),
        ).fetchall()
    return db.execute(SHIPMENT_WITH_COURIER + " ORDER BY s.id DESC").fetchall()


def last_location(shipment):
    status = shipment["status"]
    if status == services.STATUS_DELIVERED:
        return {
            "lat": shipment["dest_lat"], "lng": shipment["dest_lng"],
            "label": "Teslimat adresi",
        }
    if status == services.STATUS_IN_TRANSIT and shipment["courier_lat"] is not None:
        return {
            "lat": shipment["courier_lat"], "lng": shipment["courier_lng"],
            "label": "Kurye konumu",
        }
    if status == services.STATUS_CANCELLED:
        return None
    return {
        "lat": current_app.config["BRANCH_LAT"], "lng": current_app.config["BRANCH_LNG"],
        "label": "Şube",
    }


@bp.route("/track")
def track():
    tracking_no = request.args.get("tracking_no", "").strip().upper()
    if not tracking_no:
        return redirect(url_for("index"))

    shipment = get_db().execute(
        SHIPMENT_WITH_COURIER + " WHERE s.tracking_no = ?", (tracking_no,)
    ).fetchone()
    if shipment is None:
        flash("Bu takip numarasına ait gönderi bulunamadı.", "error")
        return redirect(url_for("index"))

    return render_template(
        "track.html", shipment=shipment, location=last_location(shipment)
    )
