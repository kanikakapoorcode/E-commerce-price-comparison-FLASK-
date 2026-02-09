## Price Compare Backend (Flask)

Backend MVP that takes a product query and returns a **normalized, comparable list of products** scraped from multiple e‑commerce sites. It focuses on:

- **Multi-site scraping** (Books To Scrape + Scrapeme demo shop)
- **Price & rating normalization** (USD cents, rating 0–5)
- **Fuzzy deduplication** across sources
- **Fast, concurrent fetching** with caching and rate limiting
- Simple, consistent **REST APIs** for search, comparison, and product detail

---

## Stack

- **Language**: Python 3.10+
- **Web**: Flask (blueprints, modular routes)
- **Scraping**: BeautifulSoup4, `requests`
- **DB**: SQLite via SQLAlchemy
- **Concurrency**: `concurrent.futures.ThreadPoolExecutor`
- **Fuzzy match**: `difflib.SequenceMatcher`
- **Caching & rate‑limit**: in‑memory TTL caches + fixed-window limiter

---

## Project Structure (key files)

- `run.py` – entrypoint to run the Flask app
- `app/main.py` – `create_app()` factory, blueprint registration
- `app/config.py` – DB URI, timeouts, TTLs, rate limits, FX rate
- `app/models/product.py` – `Product` + `ProductSource` SQLAlchemy models
- `app/extensions.py` – global `http_client`, `search_cache`, `rate_limiter`, `executor`
- `app/routes/health.py` – `/health`
- `app/routes/search.py` – `/search` (search + pagination + sorting)
- `app/routes/compare.py` – `/compare` (by ids or query)
- `app/routes/products.py` – `/products/<id>`, `/products?url=...`
- `app/services/search_service.py` – search pipeline (scrape → normalize → dedup → upsert)
- `app/services/product_service.py` – product upsert + lookup helpers
- `app/scrapers/book_scraper.py` – BooksToScrape scraper (query-filtered)
- `app/scrapers/scrapeme_scraper.py` – Scrapeme shop scraper
- `app/utils/http_client.py` – allowlisted HTTP client with retries, pacing, TTL cache
- `app/utils/ttl_cache.py` – small in‑memory TTL cache
- `app/utils/rate_limiter.py` – fixed‑window per‑IP rate limiter
- `app/utils/normalize.py` – title, price, rating normalization
- `app/utils/fuzzy.py` – fuzzy similarity wrapper
- `app/utils/api.py` – common API helpers (JSON errors, rate limit enforcement)

---

## Setup & Running

**Prerequisites**

- Python 3.10+ installed
- (Optional but recommended) use the existing virtualenv: `venv/`

**Install dependencies**

From the project root:

```bash
pip install -r requirements.txt
```

Or, using the bundled virtualenv on Windows:

```powershell
cd "D:\Assignments(Backend)\price-compare-backend"
.\venv\Scripts\pip.exe install -r requirements.txt
```

**Run the server**

```bash
python run.py
```

On Windows with the provided venv:

```powershell
cd "D:\Assignments(Backend)\price-compare-backend"
.\venv\Scripts\python.exe run.py
```

The app will start on `http://127.0.0.1:5000/` (Flask default).

---

## API Overview

### 1. Health

- **`GET /health`**
  - **Response** example:
    - `200 OK`
    - `{"status": "ok", "message": "Backend is alive", "db_ok": true}`

---

### 2. Search Products

- **`GET /search`**

**Query parameters**

- **`q`** (required): search query string.
- **`page`** (optional, default `1`): page number (1‑based).
- **`per_page`** (optional, default `20`): items per page (1–100).
- **`sort`** (optional, default `price`): `price` or `rating`.
- **`order`** (optional, default `asc`): `asc` or `desc`.

**Example**

```bash
curl "http://127.0.0.1:5000/search?q=pika&per_page=5&sort=price&order=asc"
```

**Response shape (simplified)**

```json
{
  "query": "pika",
  "cached": false,
  "sort": { "by": "price", "order": "asc" },
  "page": 1,
  "per_page": 5,
  "total": 3,
  "has_next": false,
  "results": [
    {
      "id": "sha1_of_canonical_key",
      "name": "Weedle",
      "price": {
        "currency": "USD",
        "cents": 3125,
        "amount": 31.25
      },
      "rating": { "value": 4.0, "scale": 5 },
      "sources": [
        { "source": "scrapeme_live", "url": "https://scrapeme.live/shop/Weedle/" }
      ]
    }
  ],
  "sources": {
    "books_toscrape": { "ok": true, "count": 0, "duration_ms": 2700, "error": null },
    "scrapeme_live": { "ok": true, "count": 3, "duration_ms": 3400, "error": null }
  }
}
```

- Prices are always **USD**, with:
  - **`price.cents`**: integer cents
  - **`price.amount`**: float dollars
- Ratings are normalized to **0–5** via `rating.value` and `rating.scale`.

---

### 3. Compare Products

- **`GET /compare?ids={comma_separated_ids}&by={price|rating}`**
- **`GET /compare?q={query}&by={price|rating}&k={top_k}`**

**Compare by IDs**

```bash
curl "http://127.0.0.1:5000/compare?ids=id1,id2,id3&by=price"
```

**Compare by query (top‑K)**

```bash
curl "http://127.0.0.1:5000/compare?q=pika&by=rating&k=5"
```

**Response shape (simplified)**

```json
{
  "metric": "price",
  "best_id": "f020a0075a24fec002113c5cce9a9a3550e3aa41",
  "items": [
    {
      "id": "f020a0075a24fec002113c5cce9a9a3550e3aa41",
      "name": "Weedle",
      "price": { "currency": "USD", "cents": 3125, "amount": 31.25 },
      "rating": { "value": null, "scale": 5 },
      "sources": [ { "source": "scrapeme_live", "url": "https://scrapeme.live/shop/Weedle/" } ],
      "last_updated": "2026-02-09T19:52:27.994885"
    }
  ]
}
```

---

### 4. Product Detail

- **`GET /products/{id}`**
- **`GET /products?url={product_url}`**

**Example**

```bash
curl "http://127.0.0.1:5000/products/<PRODUCT_ID>"
```

**Response shape (simplified)**

```json
{
  "id": "f020a0075a24fec002113c5cce9a9a3550e3aa41",
  "name": "Weedle",
  "canonical_key": "weedle",
  "price": { "currency": "USD", "cents": 3125, "amount": 31.25 },
  "rating": { "value": null, "scale": 5 },
  "sources": [
    { "source": "scrapeme_live", "url": "https://scrapeme.live/shop/Weedle/" }
  ],
  "source_details": [
    {
      "source": "scrapeme_live",
      "url": "https://scrapeme.live/shop/Weedle/",
      "raw": { "name": "Weedle", "price": "$31.25", "rating": null },
      "last_seen": "2026-02-09T19:52:27.994885"
    }
  ],
  "last_updated": "2026-02-09T19:52:27.994885+00:00",
  "stale": false
}
```

- If a product is **stale** (older than `PRODUCT_STALE_TTL_S`), the API:
  - Still returns the cached data with `"stale": true`.
  - Triggers a **background refresh** task to re-scrape sources and update the DB.

---

## Polite Scraping, Caching & Rate Limiting

- **Allowed domains only**: `books.toscrape.com`, `scrapeme.live`
- **Per-site pacing**: minimum interval between requests to the same host
- **HTTP client robustness**:
  - Timeouts (default `5s`)
  - Retries with exponential backoff
  - In‑memory HTML **fetch cache** (TTL‑based) to avoid duplicate requests
- **Search TTL cache**:
  - Stores normalized search results per query (default: ~10 minutes)
- **Rate limiting**:
  - Fixed-window per‑IP limit (default: 10 requests/min)
  - Returns `429` + `Retry-After` header and a structured JSON error

---

## Data Flow Diagram (DFD)

This Mermaid diagram summarizes the main workflow. You can paste it into a Mermaid renderer (e.g. `https://mermaid.live`).

```mermaid
flowchart TD

%% External Actor
Client[Client / Frontend]

%% Entry: Flask App
Client -->|HTTP GET /search, /compare, /products, /health| Flask[Flask App (Routes)]

%% Shared components
Flask --> RL[Rate Limiter<br/>FixedWindowRateLimiter]
RL -->|Allowed| Router{Which Endpoint?}
RL -->|429| Client

%% /health
Router -->|/health| Health[Health Route]
Health --> DBCheck[(SQLite DB)]
DBCheck --> Health
Health --> Client

%% /search
Router -->|/search| SearchRoute[/Search Route/]
SearchRoute --> ValidateSearch[Validate & parse query<br/>q, page, per_page, sort, order]
ValidateSearch --> SearchCache{Search TTL Cache<br/>(key=search:q)}
SearchCache -->|Hit| SearchRespCached[Build paginated response]
SearchRespCached --> Client

SearchCache -->|Miss| SearchService[Search Service]
SearchService -->|submit tasks| Exec[ThreadPoolExecutor]

subgraph Scrapers
  Exec --> BooksScraper[Books Scraper<br/>books.toscrape.com]
  Exec --> ScrapemeScraper[Scrapeme Scraper<br/>scrapeme.live]

  BooksScraper --> Http1[Polite HTTP Client]
  ScrapemeScraper --> Http2[Polite HTTP Client]

  Http1 -->|HTML| BooksBS4[BeautifulSoup Parser]
  Http2 -->|HTML| ScrapemeBS4[BeautifulSoup Parser]

  BooksBS4 --> RawItems1[Raw items<br/>{name, price_text, rating, url, source}]
  ScrapemeBS4 --> RawItems2[Raw items<br/>{name, price_text, rating, url, source}]
end

RawItems1 --> MergeRaw[Merge raw items]
RawItems2 --> MergeRaw

MergeRaw --> Normalize[Normalize & Fuzzy Dedup<br/>title→canonical_key,<br/>price→USD cents,<br/>rating→0–5,<br/>SequenceMatcher clustering]

Normalize --> Upsert[Product Service<br/>bulk upsert]
Upsert --> DB[(SQLite DB<br/>Product & ProductSource)]

Normalize --> NormResults[Canonical products<br/>{id, name, price, rating, sources}]

NormResults --> StoreSearchCache[Store in Search TTL Cache]
StoreSearchCache --> SearchResp[Build paginated + sorted response]
SearchResp --> Client

%% /compare
Router -->|/compare| CompareRoute[/Compare Route/]
CompareRoute --> CompareMode{ids or q?}

CompareMode -->|ids| LoadByIds[Fetch products by IDs<br/>from DB]
LoadByIds --> CompareSort1[Sort by metric<br/>(price or rating)]
CompareSort1 --> CompareResp1[Pick best_id + items]
CompareResp1 --> Client

CompareMode -->|q, k| CompareSearch[Call Search Service (reuse)]
CompareSearch --> CompareSort2[Sort by metric,<br/>take top K]
CompareSort2 --> CompareResp2[Pick best_id + items + sources]
CompareResp2 --> Client

%% /products
Router -->|/products/<id>| ProductById[/Product Detail by ID/]
Router -->|/products?url=| ProductByUrl[/Product Detail by URL/]

ProductById --> LoadProd[Load Product (+sources) from DB]
ProductByUrl --> LoadByUrl[Load Product via ProductSource.url join]
LoadByUrl --> LoadProd

LoadProd --> StaleCheck{Stale?<br/>age > PRODUCT_STALE_TTL}
StaleCheck -->|No| DetailResp[Build detail JSON<br/>{name, price, rating,<br/>sources, last_updated, stale=false}]
DetailResp --> Client

StaleCheck -->|Yes| ScheduleRefresh[Submit background refresh task<br/>to ThreadPoolExecutor]
ScheduleRefresh --> RefreshTask[Background refresh<br/>(per-source)]
RefreshTask --> HttpDetail[Polite HTTP Client + Scraper detail]
HttpDetail --> DetailNormalize[Re-normalize price & rating]
DetailNormalize --> UpdateDB[Update Product & ProductSource in DB]
UpdateDB --> DetailResp2[Detail JSON<br/>stale=true (client sees old but usable data)]
DetailResp2 --> Client

%% Polite HTTP internals
subgraph Polite_HTTP_Client
  Http1
  Http2
  HttpDetail
end

Polite_HTTP_Client --> Allowlist{Domain allowlist}
Allowlist --> Pace[Per-site min interval]
Pace --> Retries[Timeout + retries + backoff]
Retries --> FetchCache{Fetch TTL Cache}
FetchCache -->|Hit| ReturnCached[Return cached HTML]
FetchCache -->|Miss| DoRequest[Real HTTP GET]
DoRequest --> StoreHTML[Store HTML in cache]
StoreHTML --> ReturnHTML[Return HTML to callers]
```

---

## Notes & Possible Extensions

- Swap SQLite for another DB (e.g., PostgreSQL, MongoDB) with minimal changes to the model layer.
- Add Selenium as an optional fallback for JS-heavy sites.
- Extend allowlisted sites with more scrapers, reusing the same normalization and dedup pipeline.


