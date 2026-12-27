import sqlite3

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from werkzeug.security import generate_password_hash

from app import services
from app.auth import role_required
from app.db import get_db
from app.shipments import SHIPMENT_WITH_COURIER

bp = Blueprint("admin", __name__, url_prefix="/admin")

STAFF_ROLES = {"courier": "Kurye", "admin": "Yönetici"}
MIN_PASSWORD_LENGTH = 6

TARIFF_FIELDS = {
    "base_fee": "Açılış ücreti",
    "per_kg": "Kg başına ücret",
    "per_km": "Km başına ücret",
}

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


@bp.route("/staff", methods=("GET", "POST"))
@role_required("admin")
def staff():
    db = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "")

        error = None
        if not username or not password:
            error = "Kullanıcı adı ve şifre zorunludur."
        elif len(password) < MIN_PASSWORD_LENGTH:
            error = f"Şifre en az {MIN_PASSWORD_LENGTH} karakter olmalıdır."
        elif role not in STAFF_ROLES:
            error = "Geçerli bir rol seçin."

        if error is None:
            lat = lng = None
            if role == "courier":
                lat = current_app.config["BRANCH_LAT"]
                lng = current_app.config["BRANCH_LNG"]
            try:
                db.execute(
                    "INSERT INTO users (username, password_hash, role, current_lat, current_lng)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (username, generate_password_hash(password), role, lat, lng),
                )
                db.commit()
            except sqlite3.IntegrityError:
                error = f"{username} kullanıcı adı zaten kullanılıyor."
            else:
                flash(f"{STAFF_ROLES[role]} hesabı oluşturuldu: {username}", "success")
                return redirect(url_for("admin.staff"))

        flash(error, "error")

    members = db.execute(
        "SELECT id, username, role FROM users WHERE role IN ('courier', 'admin')"
        " ORDER BY role, username"
    ).fetchall()
    return render_template("admin/staff.html", members=members, roles=STAFF_ROLES)


@bp.route("/tariff", methods=("GET", "POST"))
@role_required("admin")
def tariff():
    db = get_db()
    if request.method == "POST":
        values = {}
        error = None
        for field, label in TARIFF_FIELDS.items():
            try:
                values[field] = round(float(request.form.get(field, "")), 2)
            except ValueError:
                error = f"{label} sayısal olmalıdır."
                break
            if not 0 <= values[field] <= 10000:
                error = f"{label} 0 ile 10000 TL arasında olmalıdır."
                break

        if error is None:
            db.execute(
                "UPDATE tariff SET base_fee = ?, per_kg = ?, per_km = ? WHERE id = 1",
                (values["base_fee"], values["per_kg"], values["per_km"]),
            )
            db.commit()
            flash("Ücret tarifesi güncellendi. Yeni gönderilerde geçerli olacak.", "success")
            return redirect(url_for("admin.tariff"))

        flash(error, "error")

    return render_template(
        "admin/tariff.html", tariff=services.get_tariff(db), fields=TARIFF_FIELDS
    )
