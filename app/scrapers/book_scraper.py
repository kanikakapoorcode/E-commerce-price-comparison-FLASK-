from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.utils.http_client import PoliteHttpClient

BASE_URL = "https://books.toscrape.com/"
SOURCE = "books_toscrape"

_RATING_MAP = {"One": 1.0, "Two": 2.0, "Three": 3.0, "Four": 4.0, "Five": 5.0}


def _matches_query(title: str, query: str) -> bool:
    q = (query or "").strip().lower()
    if not q:
        return True
    t = (title or "").lower()
    return all(tok in t for tok in q.split())


def scrape_books_by_query(
    http: PoliteHttpClient,
    *,
    query: str,
    max_pages: int = 2,
) -> list[dict]:
    """
    BooksToScrape doesn't provide a real search endpoint; we scan the first N catalogue pages
    and filter titles locally (bounded for speed/politeness).
    """
    products: list[dict] = []
    pages = max(1, min(max_pages, 5))

    for i in range(1, pages + 1):
        url = BASE_URL if i == 1 else urljoin(BASE_URL, f"catalogue/page-{i}.html")
        fr = http.get_text(url)
        if not fr.ok or not fr.text:
            raise RuntimeError(f"{SOURCE} fetch failed: {fr.error or fr.status_code}")

        soup = BeautifulSoup(fr.text, "html.parser")
        for book in soup.select(".product_pod"):
            a = book.select_one("h3 a")
            if not a:
                continue
            title = a.get("title") or a.get_text(strip=True)
            if not _matches_query(title, query):
                continue

            price_el = book.select_one(".price_color")
            price_text = price_el.get_text(strip=True) if price_el else None

            rating = None
            rating_el = book.select_one(".star-rating")
            if rating_el and rating_el.has_attr("class"):
                classes = rating_el.get("class") or []
                if len(classes) >= 2:
                    rating = _RATING_MAP.get(classes[1])

            href = a.get("href") or ""
            product_url = urljoin(urljoin(BASE_URL, "catalogue/"), href)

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


def scrape_book_detail(http: PoliteHttpClient, *, url: str) -> dict:
    fr = http.get_text(url)
    if not fr.ok or not fr.text:
        raise RuntimeError(f"{SOURCE} detail fetch failed: {fr.error or fr.status_code}")

    soup = BeautifulSoup(fr.text, "html.parser")
    title_el = soup.select_one(".product_main h1")
    title = title_el.get_text(strip=True) if title_el else None
    price_el = soup.select_one(".product_main .price_color")
    price_text = price_el.get_text(strip=True) if price_el else None

    rating = None
    rating_el = soup.select_one(".product_main .star-rating")
    if rating_el and rating_el.has_attr("class"):
        classes = rating_el.get("class") or []
        if len(classes) >= 2:
            rating = _RATING_MAP.get(classes[1])

    return {"name": title, "price_text": price_text, "rating": rating}
