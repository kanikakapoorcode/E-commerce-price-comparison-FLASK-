from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from flask import Blueprint, current_app, jsonify, request

from app.extensions import executor, http_client
from app.models import db
from app.models.product import Product
from app.scrapers.book_scraper import scrape_book_detail
from app.scrapers.scrapeme_scraper import scrape_scrapeme_detail
from app.services.product_service import get_product_by_url
from app.utils.api import enforce_rate_limit, json_error
from app.utils.normalize import normalize_price_to_usd_cents, normalize_rating_to_5

products_bp = Blueprint("products", __name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _is_stale(last_updated: datetime, *, ttl_s: int) -> bool:
    # SQLite often returns naive datetimes; treat as UTC.
    if last_updated.tzinfo is None:
        last_updated = last_updated.replace(tzinfo=timezone.utc)
    age = (_utcnow() - last_updated).total_seconds()
    return age > ttl_s


def _refresh_task(app, product_id: str) -> None:
    if http_client is None:
        return
    with app.app_context():
        p: Optional[Product] = db.session.get(Product, product_id)
        if p is None:
            return

        fx = float(app.config["FX_GBP_TO_USD"])
        best_price = None
        best_rating = None

        for src in list(p.sources):
            try:
                if src.source == "books_toscrape":
                    d = scrape_book_detail(http_client, url=src.url)
                elif src.source == "scrapeme_live":
                    d = scrape_scrapeme_detail(http_client, url=src.url)
                else:
                    continue

                money = normalize_price_to_usd_cents(d.get("price_text"), fx_gbp_to_usd=fx)
                rating = normalize_rating_to_5(d.get("rating"), scale=5.0)

                src.raw_name = d.get("name") or src.raw_name
                src.raw_price = d.get("price_text") or src.raw_price
                src.raw_rating = str(d.get("rating")) if d.get("rating") is not None else src.raw_rating
                src.last_seen = _utcnow()

                if money.cents is not None and (best_price is None or money.cents < best_price):
                    best_price = money.cents
                if rating is not None and (best_rating is None or rating > best_rating):
                    best_rating = rating
            except Exception:
                # keep going: partial refresh is fine
                continue

        if best_price is not None:
            p.price_cents = best_price
        if best_rating is not None:
            p.rating = best_rating
        p.last_updated = _utcnow()
        db.session.commit()


@products_bp.route("/products/<product_id>", methods=["GET"])
def get_product(product_id: str):
    rl_resp = enforce_rate_limit()
    if rl_resp is not None:
        return rl_resp

    p: Optional[Product] = db.session.get(Product, product_id)
    if p is None:
        return json_error("Product not found", status_code=404, code="not_found")

    ttl_s = int(current_app.config["PRODUCT_STALE_TTL_S"])
    stale = _is_stale(p.last_updated, ttl_s=ttl_s)
    if stale and executor is not None:
        app_obj = current_app._get_current_object()
        executor.submit(_refresh_task, app_obj, p.id)

    payload = p.to_detail_dict()
    payload["stale"] = stale
    return jsonify(payload), 200


@products_bp.route("/products", methods=["GET"])
def get_product_by_url_route():
    rl_resp = enforce_rate_limit()
    if rl_resp is not None:
        return rl_resp

    url = (request.args.get("url") or "").strip()
    if not url:
        return json_error("Missing required query parameter 'url'", status_code=400, code="invalid_params")

    p = get_product_by_url(url)
    if p is None:
        return json_error("Product not found for given url", status_code=404, code="not_found")

    ttl_s = int(current_app.config["PRODUCT_STALE_TTL_S"])
    stale = _is_stale(p.last_updated, ttl_s=ttl_s)
    if stale and executor is not None:
        app_obj = current_app._get_current_object()
        executor.submit(_refresh_task, app_obj, p.id)

    payload = p.to_detail_dict()
    payload["stale"] = stale
    return jsonify(payload), 200


