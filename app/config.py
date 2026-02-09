import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Use a fresh DB file name to avoid schema mismatch with any previous iterations.
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "products_v2.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Scraping + caching knobs
    USER_AGENT = os.getenv("USER_AGENT", "PriceCompareBot/1.0 (+learning-project)")
    REQUEST_TIMEOUT_S = float(os.getenv("REQUEST_TIMEOUT_S", "5"))
    REQUEST_MAX_RETRIES = int(os.getenv("REQUEST_MAX_RETRIES", "2"))
    REQUEST_BACKOFF_BASE_S = float(os.getenv("REQUEST_BACKOFF_BASE_S", "0.5"))

    SEARCH_CACHE_TTL_S = int(os.getenv("SEARCH_CACHE_TTL_S", str(10 * 60)))
    FETCH_CACHE_TTL_S = int(os.getenv("FETCH_CACHE_TTL_S", str(5 * 60)))
    PRODUCT_STALE_TTL_S = int(os.getenv("PRODUCT_STALE_TTL_S", str(24 * 60 * 60)))

    MAX_WORKERS = int(os.getenv("MAX_WORKERS", "5"))
    PER_SITE_MIN_INTERVAL_S = float(os.getenv("PER_SITE_MIN_INTERVAL_S", "1.0"))

    # Rate limiting: 10 requests/min per IP
    RATE_LIMIT_REQUESTS = int(os.getenv("RATE_LIMIT_REQUESTS", "10"))
    RATE_LIMIT_WINDOW_S = int(os.getenv("RATE_LIMIT_WINDOW_S", "60"))

    # Static FX for normalization (no external calls)
    FX_GBP_TO_USD = float(os.getenv("FX_GBP_TO_USD", "1.25"))