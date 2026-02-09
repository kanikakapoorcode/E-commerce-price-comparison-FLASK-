from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from app.models import db
from app.models.product import Product, ProductSource


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def upsert_product(
    *,
    product_id: str,
    canonical_key: str,
    display_name: str,
    currency: str,
    price_cents: int | None,
    rating: float | None,
    sources: list[dict],
) -> Product:
    """
    Upsert a canonical Product and its ProductSource rows.

    sources item schema:
      {source, url, raw_name?, raw_price?, raw_rating?}
    """
    existing: Product | None = db.session.get(Product, product_id)
    if existing is None:
        existing = Product(
            id=product_id,
            canonical_key=canonical_key,
            display_name=display_name,
            currency=currency,
            price_cents=price_cents,
            rating=rating,
            last_updated=utcnow(),
        )
        db.session.add(existing)
    else:
        existing.canonical_key = canonical_key
        existing.display_name = display_name
        existing.currency = currency
        existing.price_cents = price_cents
        existing.rating = rating
        existing.last_updated = utcnow()

    for s in sources:
        url = s["url"]
        src = s["source"]
        stmt = select(ProductSource).where(ProductSource.url == url)
        ps: ProductSource | None = db.session.execute(stmt).scalar_one_or_none()
        if ps is None:
            ps = ProductSource(
                product_id=existing.id,
                source=src,
                url=url,
                raw_name=s.get("raw_name"),
                raw_price=s.get("raw_price"),
                raw_rating=s.get("raw_rating"),
                last_seen=utcnow(),
            )
            db.session.add(ps)
        else:
            ps.product_id = existing.id
            ps.source = src
            ps.raw_name = s.get("raw_name")
            ps.raw_price = s.get("raw_price")
            ps.raw_rating = s.get("raw_rating")
            ps.last_seen = utcnow()

    db.session.commit()
    return existing


def upsert_products_bulk(products: list[dict]) -> list[Product]:
    """
    Bulk upsert wrapper that commits once.

    products item schema:
      {
        product_id, canonical_key, display_name, currency, price_cents, rating, sources:[...]
      }
    """
    saved: list[Product] = []
    for p in products:
        saved.append(
            _upsert_product_no_commit(
                product_id=p["product_id"],
                canonical_key=p["canonical_key"],
                display_name=p["display_name"],
                currency=p["currency"],
                price_cents=p.get("price_cents"),
                rating=p.get("rating"),
                sources=p.get("sources", []),
            )
        )
    db.session.commit()
    return saved


def _upsert_product_no_commit(
    *,
    product_id: str,
    canonical_key: str,
    display_name: str,
    currency: str,
    price_cents: int | None,
    rating: float | None,
    sources: list[dict],
) -> Product:
    existing: Product | None = db.session.get(Product, product_id)
    if existing is None:
        existing = Product(
            id=product_id,
            canonical_key=canonical_key,
            display_name=display_name,
            currency=currency,
            price_cents=price_cents,
            rating=rating,
            last_updated=utcnow(),
        )
        db.session.add(existing)
    else:
        existing.canonical_key = canonical_key
        existing.display_name = display_name
        existing.currency = currency
        existing.price_cents = price_cents
        existing.rating = rating
        existing.last_updated = utcnow()

    for s in sources:
        url = s["url"]
        src = s["source"]
        stmt = select(ProductSource).where(ProductSource.url == url)
        ps: ProductSource | None = db.session.execute(stmt).scalar_one_or_none()
        if ps is None:
            ps = ProductSource(
                product_id=existing.id,
                source=src,
                url=url,
                raw_name=s.get("raw_name"),
                raw_price=s.get("raw_price"),
                raw_rating=s.get("raw_rating"),
                last_seen=utcnow(),
            )
            db.session.add(ps)
        else:
            ps.product_id = existing.id
            ps.source = src
            ps.raw_name = s.get("raw_name")
            ps.raw_price = s.get("raw_price")
            ps.raw_rating = s.get("raw_rating")
            ps.last_seen = utcnow()

    return existing


def get_products_by_ids(ids: list[str]) -> list[Product]:
    if not ids:
        return []
    stmt = select(Product).where(Product.id.in_(ids))
    products = list(db.session.execute(stmt).scalars().all())
    by_id = {p.id: p for p in products}
    return [by_id[i] for i in ids if i in by_id]  # preserve caller order


def get_product_by_url(url: str) -> Product | None:
    stmt = select(Product).join(ProductSource).where(ProductSource.url == url)
    return db.session.execute(stmt).scalar_one_or_none()
