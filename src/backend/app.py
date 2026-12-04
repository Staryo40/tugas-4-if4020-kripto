"""Flask application factory."""

from __future__ import annotations
from flask import Flask
from backend.routes import create_account_blueprint, create_money_blueprint
from backend.routes.dependencies import BackendDependencies


def create_app(dependencies: BackendDependencies, *, testing: bool = False) -> Flask:
    app = Flask(__name__)
    app.config.update(TESTING=testing, MAX_CONTENT_LENGTH=90 * 1024 * 1024)
    app.register_blueprint(create_account_blueprint(dependencies))
    app.register_blueprint(create_money_blueprint(dependencies))
    return app
