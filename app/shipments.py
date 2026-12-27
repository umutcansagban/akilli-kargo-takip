from flask import (
    Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request,
    url_for,
)

from app import services
from app.auth import role_required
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


def check_access(shipment):
    user = g.user
    if (user["role"] == "customer" and shipment["customer_id"] != user["id"]) or \
            (user["role"] == "courier" and shipment["courier_id"] != user["id"]):
        abort(403)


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


def _read_shipment_form(form):
    data = {
        "sender_name": form.get("sender_name", "").strip(),
        "receiver_name": form.get("receiver_name", "").strip(),
        "delivery_address": form.get("delivery_address", "").strip(),
    }
    if not all(data.values()):
        raise ValueError("Gönderici, alıcı ve adres alanları zorunludur.")
    try:
        data["dest_lat"] = float(form.get("dest_lat", ""))
        data["dest_lng"] = float(form.get("dest_lng", ""))
    except ValueError:
        raise ValueError("Lütfen haritadan bir teslimat noktası seçin.")
    try:
        data["weight_kg"] = float(form.get("weight_kg", ""))
    except ValueError:
        raise ValueError("Ağırlık sayısal bir değer olmalıdır.")
    return data


@bp.route("/shipments/new", methods=("GET", "POST"))
@role_required("customer")
def create():
    if request.method == "POST":
        db = get_db()
        try:
            data = _read_shipment_form(request.form)
            distance_km, price = services.quote(
                db, data["dest_lat"], data["dest_lng"], data["weight_kg"]
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("create_shipment.html", form=request.form), 400

        tracking_no = services.generate_tracking_no(db)
        db.execute(
            "INSERT INTO shipments (tracking_no, customer_id, sender_name, receiver_name,"
            " delivery_address, dest_lat, dest_lng, weight_kg, distance_km, price)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                tracking_no, g.user["id"], data["sender_name"], data["receiver_name"],
                data["delivery_address"], data["dest_lat"], data["dest_lng"],
                data["weight_kg"], distance_km, price,
            ),
        )
        db.commit()
        flash(f"Gönderi oluşturuldu. Takip numaranız: {tracking_no}", "success")
        return redirect(url_for("index"))

    return render_template("create_shipment.html", form={})


@bp.route("/shipments/<int:shipment_id>")
@role_required("customer", "courier", "admin")
def detail(shipment_id):
    shipment = get_shipment(shipment_id)
    check_access(shipment)
    return render_template("shipment_live.html", shipment=shipment)


@bp.route("/courier")
@role_required("courier")
def courier_panel():
    shipments = get_db().execute(
        SHIPMENT_WITH_COURIER + " WHERE s.courier_id = ? AND s.status IN (?, ?) ORDER BY s.id",
        (g.user["id"], services.STATUS_PREPARING, services.STATUS_IN_TRANSIT),
    ).fetchall()
    return render_template("courier.html", shipments=shipments)


@bp.route("/shipments/<int:shipment_id>/cancel", methods=("POST",))
@role_required("customer")
def cancel(shipment_id):
    shipment = get_shipment(shipment_id)
    if shipment["customer_id"] != g.user["id"]:
        abort(403)

    if not services.can_cancel(shipment["status"]):
        flash("Yalnızca hazırlanma aşamasındaki gönderiler iptal edilebilir.", "error")
    else:
        db = get_db()
        db.execute(
            "UPDATE shipments SET status = ? WHERE id = ?",
            (services.STATUS_CANCELLED, shipment_id),
        )
        db.commit()
        flash(f"{shipment['tracking_no']} numaralı gönderi iptal edildi.", "info")
    return redirect(url_for("index"))


@bp.route("/shipments/<int:shipment_id>/advance", methods=("POST",))
@role_required("courier")
def advance(shipment_id):
    shipment = get_shipment(shipment_id)
    if shipment["courier_id"] != g.user["id"]:
        abort(403)

    new_status = services.next_status(shipment["status"])
    if new_status is None:
        flash("Bu gönderinin durumu artık değiştirilemez.", "error")
    else:
        db = get_db()
        db.execute(
            "UPDATE shipments SET status = ? WHERE id = ?", (new_status, shipment_id)
        )
        db.commit()
        flash(f"{shipment['tracking_no']} durumu: {new_status}", "success")
    return redirect(url_for("shipments.courier_panel"))


@bp.route("/shipments/<int:shipment_id>/assign", methods=("POST",))
@role_required("admin")
def assign(shipment_id):
    shipment = get_shipment(shipment_id)
    db = get_db()
    courier = db.execute(
        "SELECT id, username FROM users WHERE id = ? AND role = 'courier'",
        (request.form.get("courier_id", type=int),),
    ).fetchone()

    if courier is None:
        flash("Geçerli bir kurye seçin.", "error")
    elif shipment["status"] != services.STATUS_PREPARING:
        flash("Kurye yalnızca hazırlanan gönderilere atanabilir.", "error")
    else:
        db.execute(
            "UPDATE shipments SET courier_id = ? WHERE id = ?", (courier["id"], shipment_id)
        )
        db.commit()
        flash(f"{shipment['tracking_no']} gönderisi {courier['username']} kuryesine atandı.",
              "success")
    return redirect(url_for("admin.dashboard"))


def _json_error(message, status=400):
    return jsonify({"error": message}), status


@bp.route("/api/quote")
@role_required("customer")
def quote():
    lat = request.args.get("lat", type=float)
    lng = request.args.get("lng", type=float)
    weight_kg = request.args.get("weight", type=float)
    if lat is None or lng is None or weight_kg is None:
        return _json_error("lat, lng ve weight parametreleri zorunludur.")
    try:
        distance_km, price = services.quote(get_db(), lat, lng, weight_kg)
    except ValueError as exc:
        return _json_error(str(exc))
    return jsonify({"distance_km": distance_km, "price": price})


@bp.route("/api/track/<tracking_no>")
def track_api(tracking_no):
    shipment = get_db().execute(
        SHIPMENT_WITH_COURIER + " WHERE s.tracking_no = ?", (tracking_no.upper(),)
    ).fetchone()
    if shipment is None:
        return _json_error("Gönderi bulunamadı.", 404)
    return jsonify({
        "tracking_no": shipment["tracking_no"],
        "status": shipment["status"],
        "location": last_location(shipment),
    })


@bp.route("/api/shipments/<int:shipment_id>/live")
@role_required("customer", "courier", "admin")
def live_api(shipment_id):
    shipment = get_shipment(shipment_id)
    check_access(shipment)

    courier = None
    if shipment["courier_id"] is not None and shipment["courier_lat"] is not None:
        courier = {
            "name": shipment["courier_name"],
            "lat": shipment["courier_lat"],
            "lng": shipment["courier_lng"],
        }
    return jsonify({
        "tracking_no": shipment["tracking_no"],
        "status": shipment["status"],
        "branch": {
            "lat": current_app.config["BRANCH_LAT"],
            "lng": current_app.config["BRANCH_LNG"],
        },
        "destination": {"lat": shipment["dest_lat"], "lng": shipment["dest_lng"]},
        "courier": courier,
    })


@bp.route("/api/courier/location", methods=("POST",))
@role_required("courier")
def update_location():
    payload = request.get_json(silent=True) or {}
    try:
        lat = float(payload.get("lat"))
        lng = float(payload.get("lng"))
    except (TypeError, ValueError):
        return _json_error("lat ve lng sayısal olmalıdır.")
    if not services.is_valid_coordinate(lat, lng):
        return _json_error("Geçersiz konum.")

    db = get_db()
    db.execute(
        "UPDATE users SET current_lat = ?, current_lng = ? WHERE id = ?",
        (lat, lng, g.user["id"]),
    )
    db.commit()
    return jsonify({"lat": lat, "lng": lng})


@bp.route("/api/courier/route")
@role_required("courier")
def courier_route():
    db = get_db()
    courier = db.execute(
        "SELECT current_lat, current_lng FROM users WHERE id = ?", (g.user["id"],)
    ).fetchone()
    start_lat = courier["current_lat"]
    start_lng = courier["current_lng"]
    if start_lat is None or start_lng is None:
        start_lat = current_app.config["BRANCH_LAT"]
        start_lng = current_app.config["BRANCH_LNG"]

    stops = db.execute(
        "SELECT id, tracking_no, receiver_name, delivery_address, dest_lat, dest_lng"
        " FROM shipments WHERE courier_id = ? AND status = ?",
        (g.user["id"], services.STATUS_IN_TRANSIT),
    ).fetchall()
    route = services.order_route(start_lat, start_lng, stops)
    return jsonify({
        "start": {"lat": start_lat, "lng": start_lng},
        "stops": [dict(stop) for stop in route],
    })
