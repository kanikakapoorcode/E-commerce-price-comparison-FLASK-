from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from flask import Flask

from app.utils.http_client import PoliteHttpClient
from app.utils.rate_limiter import FixedWindowRateLimiter
from app.utils.ttl_cache import TTLCache

# Initialized by init_extensions()
http_client: PoliteHttpClient | None = None
search_cache: TTLCache[str, dict] | None = None
rate_limiter: FixedWindowRateLimiter | None = None
executor: ThreadPoolExecutor | None = None


ALLOWED_DOMAINS = {"books.toscrape.com", "scrapeme.live"}


def init_extensions(app: Flask) -> None:
    global http_client, search_cache, rate_limiter, executor

    http_client = PoliteHttpClient(
        user_agent=app.config["USER_AGENT"],
        timeout_s=app.config["REQUEST_TIMEOUT_S"],
        max_retries=app.config["REQUEST_MAX_RETRIES"],
        backoff_base_s=app.config["REQUEST_BACKOFF_BASE_S"],
        fetch_cache_ttl_s=app.config["FETCH_CACHE_TTL_S"],
        per_site_min_interval_s=app.config["PER_SITE_MIN_INTERVAL_S"],
        allowed_domains=ALLOWED_DOMAINS,
    )

    search_cache = TTLCache[str, dict](ttl_s=app.config["SEARCH_CACHE_TTL_S"], max_items=1024)

    rate_limiter = FixedWindowRateLimiter(
        limit=app.config["RATE_LIMIT_REQUESTS"],
        window_s=app.config["RATE_LIMIT_WINDOW_S"],
    )

    executor = ThreadPoolExecutor(max_workers=app.config["MAX_WORKERS"])


