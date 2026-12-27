import os
from flask import Flask, g, render_template


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="dev-secret-key-change-in-production",
        DATABASE=os.path.join(app.root_path, "..", "kargo.db"),
        BRANCH_LAT=41.0082,
        BRANCH_LNG=28.9784,
    )

    if test_config is not None:
        app.config.update(test_config)

    from app import db
    db.init_app(app)
    with app.app_context():
        db.init_db()

    from app import auth
    app.register_blueprint(auth.bp)

    from app import shipments
    app.register_blueprint(shipments.bp)

    from app import admin
    app.register_blueprint(admin.bp)

    @app.route("/")
    def index():
        items = shipments.list_shipments_for(g.user) if g.user else []
        return render_template("index.html", shipments=items)

    return app
