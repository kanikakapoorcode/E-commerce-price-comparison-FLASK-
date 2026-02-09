from __future__ import annotations

import re
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from app.utils.http_client import PoliteHttpClient

BASE_URL = "https://scrapeme.live/"
SOURCE = "scrapeme_live"


def _parse_star_rating_aria(aria: str | None) -> float | None:
    """
    aria-label like: "Rated 4.00 out of 5"
    """
    if not aria:
        return None
    m = re.search(r"Rated\s+([\d.]+)\s+out\s+of\s+([\d.]+)", aria, flags=re.I)
    if not m:
        return None
    try:
        val = float(m.group(1))
        scale = float(m.group(2))
        if scale <= 0:
            return None
        # already out of 5 typically; still normalize to 5 to be safe
        return (val / scale) * 5.0
    except Exception:
        return None


def scrape_scrapeme_by_query(http: PoliteHttpClient, *, query: str, max_pages: int = 1) -> list[dict]:
    q = (query or "").strip()
    if not q:
        return []

    products: list[dict] = []
    pages = max(1, min(max_pages, 3))

    for page in range(1, pages + 1):
        url = urljoin(
            BASE_URL,
            f"shop/?s={quote_plus(q)}&post_type=product&paged={page}",
        )
        fr = http.get_text(url)
        if not fr.ok or not fr.text:
            raise RuntimeError(f"{SOURCE} fetch failed: {fr.error or fr.status_code}")

        soup = BeautifulSoup(fr.text, "html.parser")
        for li in soup.select("ul.products li.product"):
            a = li.select_one("a.woocommerce-LoopProduct-link")
            if not a:
                continue
            href = a.get("href")
            if not href:
                continue
            product_url = urljoin(BASE_URL, href)

            title_el = li.select_one("h2.woocommerce-loop-product__title")
            title = title_el.get_text(strip=True) if title_el else None

            price_el = li.select_one("span.price")
            price_text = price_el.get_text(" ", strip=True) if price_el else None

            rating_el = li.select_one("div.star-rating")
            rating = _parse_star_rating_aria(rating_el.get("aria-label") if rating_el else None)

            if not title:
                continue

            products.append(
                {
                    "name": title,
                    "price_text": price_text,
                    "rating": rating,
                    "url": product_url,
                    "source": SOURCE,
                    "raw_name": title,
                    "raw_price": price_text,
                    "raw_rating": str(rating) if rating is not None else None,
                }
            )

    return products


def scrape_scrapeme_detail(http: PoliteHttpClient, *, url: str) -> dict:
    fr = http.get_text(url)
    if not fr.ok or not fr.text:
        raise RuntimeError(f"{SOURCE} detail fetch failed: {fr.error or fr.status_code}")

    soup = BeautifulSoup(fr.text, "html.parser")
    title_el = soup.select_one("h1.product_title")
    title = title_el.get_text(strip=True) if title_el else None

    price_el = soup.select_one("p.price")
    price_text = price_el.get_text(" ", strip=True) if price_el else None

    rating_el = soup.select_one("div.woocommerce-product-rating div.star-rating")
    rating = _parse_star_rating_aria(rating_el.get("aria-label") if rating_el else None)

    return {"name": title, "price_text": price_text, "rating": rating}


