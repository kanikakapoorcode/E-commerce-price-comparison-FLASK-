from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.search_service import search_products
from app.utils.api import enforce_rate_limit, json_error

search_bp = Blueprint("search", __name__)


def _parse_int(name: str, default: int, *, min_v: int, max_v: int) -> int:
    raw = request.args.get(name, None)
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except ValueError:
        raise ValueError(f"Invalid integer for '{name}'")
    if v < min_v or v > max_v:
        raise ValueError(f"'{name}' must be between {min_v} and {max_v}")
    return v


def _stable_sort(items: list[dict], *, sort_by: str, order: str) -> list[dict]:
    reverse = order == "desc"

    if sort_by == "rating":

        def key(p: dict):
            v = p.get("rating", {}).get("value")
            v = float(v) if v is not None else None
            # missing rating always last
            return (v is None, -(v or 0.0), p["id"])

    else:

        def key(p: dict):
            cents = p.get("price", {}).get("cents")
            cents = int(cents) if cents is not None else None
            # missing price always last
            return (cents is None, cents if cents is not None else 10**18, p["id"])

    return sorted(items, key=key, reverse=reverse)


@search_bp.route("/search", methods=["GET"])
def search():
    rl_resp = enforce_rate_limit()
    if rl_resp is not None:
        return rl_resp

    q = (request.args.get("q") or "").strip()
    if not q:
        return json_error("Missing required query parameter 'q'", status_code=400, code="invalid_query")
    if len(q) > 200:
        return json_error("'q' is too long", status_code=400, code="invalid_query")

    try:
        page = _parse_int("page", 1, min_v=1, max_v=1000)
        per_page = _parse_int("per_page", 20, min_v=1, max_v=100)
    except ValueError as e:
        return json_error(str(e), status_code=400, code="invalid_params")

    sort_by = (request.args.get("sort") or "price").strip().lower()
    order = (request.args.get("order") or "asc").strip().lower()
    if sort_by not in {"price", "rating"}:
        return json_error("sort must be one of: price, rating", status_code=400, code="invalid_params")
    if order not in {"asc", "desc"}:
        return json_error("order must be one of: asc, desc", status_code=400, code="invalid_params")

    sr = search_products(query=q)
    items = _stable_sort(sr.products, sort_by=sort_by, order=order)

    total = len(items)
    start = (page - 1) * per_page
    end = start + per_page
    page_items = items[start:end] if start < total else []

    payload = {
        "query": q,
        "cached": sr.cached,
        "sort": {"by": sort_by, "order": order},
        "page": page,
        "per_page": per_page,
        "total": total,
        "has_next": end < total,
        "results": page_items,
        "sources": sr.sources,
    }
    if total == 0:
        payload["message"] = "No results found"

    return jsonify(payload), 200

