from flask import Flask
from .db import db, init_db
from .config import get_database_url


def create_app() -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.secret_key = "buyer-scraper-dev-secret"
    app.config["SQLALCHEMY_DATABASE_URI"] = get_database_url()
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    init_db(app)

    from .routes.dashboard import bp as dashboard_bp
    from .routes.sources import bp as sources_bp
    from .routes.results import bp as results_bp
    from .routes.config_routes import bp as config_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(sources_bp)
    app.register_blueprint(results_bp)
    app.register_blueprint(config_bp)

    return app
