from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

# Ensure model classes are registered before db.create_all() runs.
from app.models.product import Product, ProductSource  # noqa: F401,E402