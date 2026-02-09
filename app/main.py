import logging

from flask import Flask
from app.config import Config
from app.extensions import init_extensions
from app.models import db

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    init_extensions(app)
    db.init_app(app)

    with app.app_context():
        db.create_all()

    from app.routes.health import health_bp
    from app.routes.search import search_bp
    from app.routes.compare import compare_bp
    from app.routes.products import products_bp
    
    app.register_blueprint(health_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(compare_bp)
    app.register_blueprint(products_bp)
    
    return app
