from flask import Flask, render_template
from config import config_by_name
from app.extensions import db, login_manager, csrf


def create_app(config_name="development"):
    """Application factory: builds and returns a configured Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Check your .env file.")

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app import models  # noqa: F401  (registers all model classes)

    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.recruiter import recruiter_bp
    from app.routes.candidate import candidate_bp
    from app.routes.jobs import jobs_bp
    from app.routes.resumes import resumes_bp

    for blueprint in (main_bp, auth_bp, admin_bp, recruiter_bp, candidate_bp, jobs_bp, resumes_bp):
        app.register_blueprint(blueprint)

    register_error_handlers(app)
    return app


def register_error_handlers(app):
    @app.errorhandler(403)
    def forbidden(e):
        return render_template(
            "errors/error.html", code=403, title="Access denied",
            message="You don't have permission to view this page.",
        ), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template(
            "errors/error.html", code=404, title="Page not found",
            message="The page you are looking for doesn't exist.",
        ), 404

    @app.errorhandler(413)
    def too_large(e):
        return render_template(
            "errors/error.html", code=413, title="File too large",
            message="The uploaded file is larger than the 5 MB limit.",
        ), 413

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template(
            "errors/error.html", code=500, title="Something went wrong",
            message="An unexpected error occurred. Please try again later.",
        ), 500