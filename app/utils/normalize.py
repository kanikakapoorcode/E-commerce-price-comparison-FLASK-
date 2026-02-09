from __future__ import annotations

import re
from dataclasses import dataclass


STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "for",
    "with",
    "to",
    "of",
    "in",
    "on",
    "by",
    "new",
    "best",
}


@dataclass(frozen=True)
class NormalizedMoney:
    currency: str
    cents: int | None


def canonicalize_title(title: str) -> str:
    t = title.lower()
    t = re.sub(r"[^a-z0-9\s]+", " ", t)
    tokens = [tok for tok in t.split() if tok and tok not in STOPWORDS]
    return " ".join(tokens)


def _parse_price_number(text: str) -> float | None:
    if not text:
        return None
    cleaned = re.sub(r"[^\d.]+", "", text)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def normalize_price_to_usd_cents(price_text: str | None, *, fx_gbp_to_usd: float) -> NormalizedMoney:
    """
    Normalize into USD cents. If source shows GBP (£), apply static FX.
    """
    if not price_text:
        return NormalizedMoney(currency="USD", cents=None)

    num = _parse_price_number(price_text)
    if num is None:
        return NormalizedMoney(currency="USD", cents=None)

    is_gbp = "£" in price_text
    usd = num * (fx_gbp_to_usd if is_gbp else 1.0)
    cents = int(round(usd * 100))
    return NormalizedMoney(currency="USD", cents=cents)


def normalize_rating_to_5(rating: float | None, *, scale: float = 5.0) -> float | None:
    if rating is None:
        return None
    try:
        r = float(rating)
    except Exception:
        return None
    if scale <= 0:
        return None
    r = (r / scale) * 5.0
    return max(0.0, min(5.0, r))


