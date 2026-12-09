import os
from flask import Flask


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY="dev-secret-key-change-in-production",
        DATABASE=os.path.join(app.root_path, "..", "kargo.db"),
    )

    if test_config is not None:
        app.config.update(test_config)

    @app.route("/")
    def index():
        return {
            "status": "ok",
            "project": "Akıllı Kargo Takip",
        }

    return app