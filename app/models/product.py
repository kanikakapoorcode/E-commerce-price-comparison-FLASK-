from __future__ import annotations

from datetime import datetime, timezone

from app.models import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Product(db.Model):
    """
    Canonical product record after normalization + fuzzy dedup.
    """

    __tablename__ = "products"

    # Stable deterministic ID (sha1 of canonical_key)
    id = db.Column(db.String(40), primary_key=True)

    canonical_key = db.Column(db.String(512), nullable=False, index=True)
    display_name = db.Column(db.String(512), nullable=False)

    currency = db.Column(db.String(8), nullable=False, default="USD")
    price_cents = db.Column(db.Integer, nullable=True)

    rating = db.Column(db.Float, nullable=True)  # normalized to 0..5
    rating_scale = db.Column(db.Integer, nullable=False, default=5)

    last_updated = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    sources = db.relationship("ProductSource", back_populates="product", cascade="all, delete-orphan")

    def to_summary_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.display_name,
            "price": {
                "currency": self.currency,
                "cents": self.price_cents,
                "amount": (self.price_cents / 100.0) if self.price_cents is not None else None,
            },
            "rating": {"value": self.rating, "scale": self.rating_scale},
            "sources": [{"source": s.source, "url": s.url} for s in self.sources],
            "last_updated": self.last_updated.isoformat(),
        }

    def to_detail_dict(self) -> dict:
        return {
            **self.to_summary_dict(),
            "canonical_key": self.canonical_key,
            "source_details": [s.to_dict() for s in self.sources],
        }


class ProductSource(db.Model):
    __tablename__ = "product_sources"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.String(40), db.ForeignKey("products.id"), nullable=False, index=True)

    source = db.Column(db.String(64), nullable=False, index=True)
    url = db.Column(db.String(1000), nullable=False, unique=True, index=True)

    raw_name = db.Column(db.String(512), nullable=True)
    raw_price = db.Column(db.String(128), nullable=True)
    raw_rating = db.Column(db.String(128), nullable=True)

    last_seen = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    product = db.relationship("Product", back_populates="sources")

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "url": self.url,
            "raw": {"name": self.raw_name, "price": self.raw_price, "rating": self.raw_rating},
            "last_seen": self.last_seen.isoformat(),
        }
