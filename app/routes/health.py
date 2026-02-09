from flask import Blueprint, jsonify

from app.models import db

health_bp = Blueprint("health", __name__)

@health_bp.route("/health", methods=["GET"])
def health():
    try:
        db.session.execute(db.text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return jsonify({
        "status": "ok",
        "message": "Backend is alive",
        "db_ok": db_ok,
    }), 200
