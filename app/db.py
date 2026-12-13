import sqlite3

import click
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'courier', 'customer')),
    current_lat REAL,
    current_lng REAL
);

CREATE TABLE IF NOT EXISTS shipments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_no TEXT UNIQUE NOT NULL,
    customer_id INTEGER NOT NULL REFERENCES users (id),
    courier_id INTEGER REFERENCES users (id),
    sender_name TEXT NOT NULL,
    receiver_name TEXT NOT NULL,
    delivery_address TEXT NOT NULL,
    dest_lat REAL NOT NULL,
    dest_lng REAL NOT NULL,
    weight_kg REAL NOT NULL,
    distance_km REAL NOT NULL,
    price REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'Hazırlanıyor'
        CHECK (status IN ('Hazırlanıyor', 'Dağıtımda', 'Teslim Edildi', 'İptal Edildi')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


@click.command("init-db")
def init_db_command():
    init_db()
    click.echo("Veritabanı hazırlandı.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
