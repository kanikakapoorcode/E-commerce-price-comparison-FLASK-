from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.product_service import get_products_by_ids
from app.services.search_service import search_products
from app.utils.api import enforce_rate_limit, json_error

compare_bp = Blueprint("compare", __name__)


def _sort_for_compare(items: list[dict], *, metric: str) -> list[dict]:
    if metric == "rating":
        def key(p: dict):
            v = p.get("rating", {}).get("value")
            v = float(v) if v is not None else None
            # missing last; highest first
            return (v is None, -(v or 0.0), p["id"])
        return sorted(items, key=key)

    # price
    def key(p: dict):
        cents = p.get("price", {}).get("cents")
        cents = int(cents) if cents is not None else None
        # missing last; lowest first
        return (cents is None, cents if cents is not None else 10**18, p["id"])
    return sorted(items, key=key)


@compare_bp.route("/compare", methods=["GET"])
def compare():
    rl_resp = enforce_rate_limit()
    if rl_resp is not None:
        return rl_resp

    ids_raw = (request.args.get("ids") or "").strip()
    q = (request.args.get("q") or "").strip()

    metric = (request.args.get("by") or "price").strip().lower()
    if metric not in {"price", "rating"}:
        return json_error("by must be one of: price, rating", status_code=400, code="invalid_params")

    if ids_raw:
        ids = [s.strip() for s in ids_raw.split(",") if s.strip()]
        if not ids:
            return json_error("No valid ids provided", status_code=400, code="invalid_params")
        products = get_products_by_ids(ids)
        items = [p.to_summary_dict() for p in products]
        # best by metric
        ranked = _sort_for_compare(items, metric=metric)
        best_id = ranked[0]["id"] if ranked else None
        return jsonify({"metric": metric, "best_id": best_id, "items": ranked}), 200

    if q:
        try:
            k = int(request.args.get("k") or "5")
        except ValueError:
            return json_error("k must be an integer", status_code=400, code="invalid_params")
        if k < 1 or k > 50:
            return json_error("k must be between 1 and 50", status_code=400, code="invalid_params")

        sr = search_products(query=q)
        ranked = _sort_for_compare(sr.products, metric=metric)
        topk = ranked[:k]
        best_id = topk[0]["id"] if topk else None
        return jsonify({"query": q, "cached": sr.cached, "metric": metric, "best_id": best_id, "items": topk, "sources": sr.sources}), 200

    return json_error("Provide either ids=... or q=...", status_code=400, code="invalid_params")


