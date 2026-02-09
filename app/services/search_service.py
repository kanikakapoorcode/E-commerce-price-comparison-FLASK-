from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from flask import current_app

from app.extensions import executor, http_client, search_cache
from app.scrapers.book_scraper import scrape_books_by_query
from app.scrapers.scrapeme_scraper import scrape_scrapeme_by_query
from app.services.product_service import upsert_products_bulk
from app.utils.fuzzy import similarity
from app.utils.normalize import canonicalize_title, normalize_price_to_usd_cents, normalize_rating_to_5


@dataclass
class SearchResult:
    cached: bool
    products: list[dict]
    sources: dict


def _sha1(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def _stable_sort(items: list[dict], *, sort_by: str, order: str) -> list[dict]:
    reverse = order == "desc"

    def key(p: dict):
        if sort_by == "rating":
            val = p.get("rating")
            # missing ratings go last
            primary = (-1.0 if val is None else float(val))
            # We'll invert logic via reverse flag below; keep deterministic.
            return (val is None, primary, p["id"])
        # price
        cents = p.get("price", {}).get("cents")
        primary = (10**18 if cents is None else int(cents))
        return (cents is None, primary, p["id"])

    sorted_items = sorted(items, key=key, reverse=reverse)
    return sorted_items


def _dedup_and_normalize(raw_items: list[dict]) -> list[dict]:
    fx_gbp_to_usd = float(current_app.config["FX_GBP_TO_USD"])
    threshold = 0.86

    clusters: list[dict] = []
    for item in raw_items:
        name = item.get("name") or ""
        canon = canonicalize_title(name)
        if not canon:
            continue

        money = normalize_price_to_usd_cents(item.get("price_text"), fx_gbp_to_usd=fx_gbp_to_usd)
        rating = normalize_rating_to_5(item.get("rating"), scale=5.0)

        best_idx = None
        best_sim = 0.0
        for idx, c in enumerate(clusters):
            s = similarity(c["canonical_key"], canon)
            if s > best_sim:
                best_sim = s
                best_idx = idx

        if best_idx is not None and best_sim >= threshold:
            c = clusters[best_idx]
            c["canonical_candidates"].add(canon)
            if len(name) > len(c["display_name"]):
                c["display_name"] = name
            if money.cents is not None:
                if c["price_cents"] is None or money.cents < c["price_cents"]:
                    c["price_cents"] = money.cents
            if rating is not None:
                if c["rating"] is None or rating > c["rating"]:
                    c["rating"] = rating
            c["sources_by_url"][item["url"]] = {
                "source": item["source"],
                "url": item["url"],
                "raw_name": item.get("raw_name"),
                "raw_price": item.get("raw_price"),
                "raw_rating": item.get("raw_rating"),
            }
        else:
            clusters.append(
                {
                    "canonical_key": canon,
                    "canonical_candidates": {canon},
                    "display_name": name,
                    "currency": money.currency,
                    "price_cents": money.cents,
                    "rating": rating,
                    "sources_by_url": {
                        item["url"]: {
                            "source": item["source"],
                            "url": item["url"],
                            "raw_name": item.get("raw_name"),
                            "raw_price": item.get("raw_price"),
                            "raw_rating": item.get("raw_rating"),
                        }
                    },
                }
            )

    normalized: list[dict] = []
    for c in clusters:
        canonical_key = min(c["canonical_candidates"])
        pid = _sha1(canonical_key)
        normalized.append(
            {
                "product_id": pid,
                "id": pid,
                "canonical_key": canonical_key,
                "display_name": c["display_name"],
                "currency": "USD",
                "price_cents": c["price_cents"],
                "rating": c["rating"],
                "sources": list(c["sources_by_url"].values()),
            }
        )
    return normalized


def search_products(*, query: str) -> SearchResult:
    if search_cache is None:
        raise RuntimeError("search_cache not initialized")

    q = (query or "").strip()
    if not q:
        return SearchResult(cached=False, products=[], sources={})

    cache_key = f"search:{q.lower()}"
    cached = search_cache.get(cache_key)
    if cached is not None:
        return SearchResult(cached=True, products=cached["products"], sources=cached.get("sources", {}))

    if executor is None or http_client is None:
        raise RuntimeError("extensions not initialized")

    sources: dict = {}
    raw: list[dict] = []

    def run(name: str, fn):
        t0 = time.time()
        try:
            items = fn()
            dur = int((time.time() - t0) * 1000)
            sources[name] = {"ok": True, "count": len(items), "duration_ms": dur, "error": None}
            return items
        except Exception as e:
            dur = int((time.time() - t0) * 1000)
            sources[name] = {"ok": False, "count": 0, "duration_ms": dur, "error": str(e)}
            return []

    futures = {
        "books_toscrape": executor.submit(
            run, "books_toscrape", lambda: scrape_books_by_query(http_client, query=q, max_pages=2)
        ),
        "scrapeme_live": executor.submit(
            run, "scrapeme_live", lambda: scrape_scrapeme_by_query(http_client, query=q, max_pages=1)
        ),
    }

    for f in futures.values():
        raw.extend(f.result())

    normalized = _dedup_and_normalize(raw)
    # Persist canonical products; then format API response summaries.
    upsert_products_bulk(normalized)

    products_api = [
        {
            "id": p["id"],
            "name": p["display_name"],
            "price": {
                "currency": "USD",
                "cents": p.get("price_cents"),
                "amount": (p["price_cents"] / 100.0) if p.get("price_cents") is not None else None,
            },
            "rating": {"value": p.get("rating"), "scale": 5},
            "sources": [{"source": s["source"], "url": s["url"]} for s in p.get("sources", [])],
        }
        for p in normalized
    ]

    payload = {"products": products_api, "sources": sources, "generated_at": time.time()}
    search_cache.set(cache_key, payload)
    return SearchResult(cached=False, products=products_api, sources=sources)


