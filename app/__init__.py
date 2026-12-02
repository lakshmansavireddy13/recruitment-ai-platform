from flask import Flask
from config import config_by_name
from app.extensions import db


def create_app(config_name="development"):
    """Application factory: builds and returns a configured Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Check your .env file.")

    db.init_app(app)

    from app import models  # noqa: F401  (registers all model classes)

    from app.routes.main import main_bp
    app.register_blueprint(main_bp)

    return app