# Reels-Fetching Strategy (3-Layer Approach)

1. **Input Normalization (`backend/normalizer.py`)**
   - Accepts `@handle`, `instagram.com/<handle>/`, `instagram.com/reel/<id>/`, `youtube.com/...`, or `youtu.be/...`.
   - Strips tracking query parameters and normalizes into `{ platform, target_type, handle, target_id, canonical_url, cache_key }`.

2. **Server-Side Reels & Metadata Fetcher + Cache (`backend/fetcher.py`, `backend/cache.py`)**
   - Runs strictly server-side via `httpx` inside FastAPI (`POST /api/analyze`).
   - **Instagram:** Attempts public `web_profile_info` and public HTML OpenGraph/meta extraction (bio, public reel captions, durations, timestamps).
   - **YouTube:** Attempts public `oembed` and page OpenGraph metadata (title, author, description).
   - **Cache:** Stores normalized fetch results in SQLite + in-memory cache with a 20-minute TTL to avoid rate limits on repeat requests.

3. **Resilient Fallback Mode (`backend/scorer.py`)**
   - If Instagram/YouTube blocks the request (403/429/login wall), times out, or the account is private/sparse, the backend never crashes or leaves `--%` / `pending link` hanging.
   - Falls back cleanly to `data_mode: "fallback"` (or `"partial"` when only OG/bio signals are available), scoring from available URL/handle/caption signals + `business_type` niche benchmarks without fabricating private metrics.
