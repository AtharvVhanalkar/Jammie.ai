# `rate-rost` (Jammie — Content Score & Roast) — AI Handoff & Architecture Guide

This document summarizes the full architecture, technical decisions, problems solved, API contracts, and operational notes for **`rate-rost`**, a web tool for **Jammie (`https://jammie.ai`)** that evaluates an Instagram or YouTube account/video, generates an ego-stinging roast, computes a 4-part scorecard, and builds a 7-day fix plan.

---

## 1. Tech Stack

- **Frontend:** Vanilla HTML/CSS/JS (`index.html`, `results.html`, `styles.css`, `app.js`, `results.js`) — editorial lowercase UI (`#D8162C` red checkered canvas, `#FDFBF2` cream surfaces, `#1E1918` espresso text, `Barlow Condensed` + `Plus Jakarta Sans`).
- **Backend:** Python 3.13 + **FastAPI** + **Uvicorn** + **httpx** + **Pydantic** + **python-dotenv** (`requirements.txt`).
- **Caching:** Two-tier **in-memory + SQLite** TTL cache (`backend/cache.py` -> `backend/cache.db`, 45-minute TTL).
- **AI Generation:** **Google AI Studio (Gemini REST API)** via `httpx` (`gemini-4-hydrogen` configured in `.env`), with deterministic Python fallback when no API key is present or an upstream call fails.
- **Testing:** Python `unittest` + `fastapi.testclient.TestClient` (`tests/test_backend.py`).

---

## 2. Repository Structure

```text
rate-rost/
├── index.html              # Landing page (input form + business type dropdown)
├── results.html            # Results page (overall score, roast, 4-metric scorecard, 7-day plan, share modal, waitlist CTA)
├── styles.css              # Shared Jammie styling & animations
├── app.js                  # Client-side strict URL/handle validation, dropdown, navigation to results.html
├── results.js              # Query-param hydration, POST /api/analyze fetch + fallback, scorecard/plan rendering, share modal
├── requirements.txt        # fastapi, uvicorn, httpx, python-dotenv
├── .env                    # Local secrets (GITIGNORED — holds GEMINI_API_KEY, GEMINI_MODEL, ALLOWED_ORIGINS, RATE_LIMIT_PER_MINUTE)
├── .env.example            # Safe template with dummy values only
├── .gitignore              # Excludes __pycache__/, *.py[cod], backend/cache.db, .env, .DS_Store
├── README.md               # Original frontend overview
├── PROJECT_HANDOFF.md      # This handoff guide
├── backend/
│   ├── __init__.py
│   ├── STRATEGY.md         # 3-layer Reels-fetching strategy summary
│   ├── config.py           # Loads .env via python-dotenv (get_gemini_api_key, get_gemini_model, get_allowed_origins, get_rate_limit_per_minute)
│   ├── normalizer.py       # Strict platform validator & URL/handle normalizer (NormalizedTarget)
│   ├── cache.py            # Thread-safe memory + SQLite TTL cache (MetadataCache, 45-min default TTL)
│   ├── fetcher.py          # Server-side top-10 Reels & YouTube metadata fetcher (FetchedProfile, ReelItem)
│   ├── scorer.py           # Deterministic rubric scorer, plain-language evidence notes, roast, & 7-day plan
│   ├── ai_analyzer.py      # Low-temp (0.25) Gemini REST pipeline grounded strictly in fetched signals
│   └── main.py             # FastAPI app, CORS, per-IP rate limiter, /api/health, /api/analyze, static file mount
└── tests/
    └── test_backend.py     # Unit & API integration tests (8 tests)
```

---

## 3. End-to-End Request Lifecycle

1. **User Input (`index.html` + `app.js`):**
   - User pastes an Instagram or YouTube link (or `@handle`) and selects a business type (`clothing brand`, `restaurant & cafe`, `beauty & skincare`, `fitness & wellness`, `saas & tech`, `local business`, `creator / personal brand`, `other`).
   - `app.js` (`detectSocialPlatform`) performs strict hostname/path validation before navigating to `results.html?social=...&category=...`.
2. **Results Hydration (`results.js`):**
   - Immediately populates the `social` and `type` header chips.
   - Calls `POST /api/analyze` (same-origin first; falls back to `http://127.0.0.1:8000/api/analyze` if same-origin returns `404`/`405`/`501`).
3. **Backend Pipeline (`backend/main.py`):**
   - Enforces per-IP sliding-window rate limit (`RATE_LIMIT_PER_MINUTE`, default `20`).
   - Validates and normalizes `url` via `normalize_input()` (rejects invalid/spoofed links with HTTP `400`).
   - Checks `MetadataCache` under `analysis_v2:{target.cache_key}:{clean_type}` (45-min TTL) for repeat-lookup consistency.
   - Calls `fetch_target_metadata()` (cached by `target.cache_key`) to retrieve up to the **top 10 Reels** (`MAX_TOP_REELS = 10`, ranked by `view_count`, `like_count`, `timestamp`).
   - Calls `analyze_with_ai_or_fallback()`:
     - Computes the 4 scorecard metrics and `overall_score` **deterministically in Python** (`score_with_rubric`, `compute_overall_score`).
     - If `GEMINI_API_KEY` is configured, calls Gemini (`temperature: 0.25`, `responseMimeType: "application/json"`) to generate the `roast`, `scorecard_notes`, and `seven_day_plan` grounded strictly in fetched posts.
     - Always preserves the Python-computed numeric scores; falls back to `build_analysis_response()` if the API key is missing or Gemini fails.
   - Caches and returns the JSON payload.

---

## 4. Problems Encountered & Solutions Implemented

### Problem 1: Instagram Blocks Unauthenticated Scraping & Rotates GraphQL IDs
- **Issue:** Direct browser requests fail due to CORS, and Instagram frequently rate-limits or login-walls unauthenticated profile scrapes.
- **Solution (3-Layer Strategy):**
  1. **Input Normalization (`backend/normalizer.py`):** Normalizes `@handle`, `/reel/<code>`, `/<handle>/reels/`, `youtube.com/...`, and `youtu.be/...` into canonical URLs and cache keys.
  2. **Server-Side Fetcher + Cache (`backend/fetcher.py`, `backend/cache.py`):** Attempts Instagram `web_profile_info` + OpenGraph HTML extraction (or YouTube `oembed` + OpenGraph) strictly server-side with 5.5s timeouts, ranking and capping results at `MAX_TOP_REELS = 10` and caching in SQLite.
  3. **Zero-Crash Resilient Fallback (`backend/scorer.py`):** If blocked (`403`/`429`/login wall), `data_mode` drops cleanly to `"partial"` or `"fallback"` and scores using available public signals + category rubrics without ever crashing or fabricating private metrics.

### Problem 2: Spoofed Domains & Loose Client-Side Validation
- **Issue:** Simple substring checks like `value.includes("instagram.com")` falsely accepted spoofed domains (`notinstagram.com`, `youtube.com.evil.example`, `https://evil.com/?next=instagram.com`) and local file paths.
- **Solution:** Implemented strict `urlparse` hostname allowlists (`_IG_HOSTS`, `_YT_HOSTS`, `_YOUTU_BE_HOSTS`) and path segment regexes in `backend/normalizer.py`, mirrored in `app.js` (`detectSocialPlatform`). Invalid inputs return HTTP `400` with `"Please enter a valid Instagram or YouTube profile, Reel, or video link."`.

### Problem 3: Inconsistent AI Scores & Hallucinated Metrics
- **Issue:** Letting an LLM freely invent numeric scores at high temperature causes inconsistent scores on repeat runs and risks fabricating unretrieved metrics (saves, shares, watch-time, hidden reach).
- **Solution:**
  - `score_with_rubric()` and `compute_overall_score()` in `backend/scorer.py` compute all 4 metric scores (`hook_strength`, `pacing_retention`, `brand_niche_fit`, `cta_conversion`) and `overall_score` deterministically in backend code.
  - `backend/ai_analyzer.py` uses `temperature: 0.25`, passes only fetched Reel signals + computed scores, and `_merge_ai_output()` **ignores any AI-altered numbers**, preserving the Python rubric scores.
  - `MetadataCache` caches final responses per `analysis_v2:{cache_key}:{business_type}` for 45 minutes.

### Problem 4: Marketing Jargon & Abbreviations in Generated Copy
- **Issue:** AI and template outputs often include short forms (`CTA`, `ROI`, `KPI`, `D2C`, `B2B`, `CTR`, `SEO`, `URL`, `DM`) that feel robotic or unclear.
- **Solution:** Updated `backend/ai_analyzer.py` prompt rules and `backend/scorer.py` templates to forbid those abbreviations, enforce simple everyday words, and return `scorecard_notes` grounded in observed post counts/patterns. Verified with regex assertions in `tests/test_backend.py`.

### Problem 5: `Failed to fetch` When Frontend Runs on a Separate Static Server
- **Issue:** Running `python3 -m http.server 4173` (or VS Code Live Server on `5500`) serves static files only and returns `501`/`404` on `POST /api/analyze`.
- **Solution:**
  - `backend/main.py` mounts the repo root via `StaticFiles(..., html=True)` so running `uvicorn` on port `4173` serves both frontend and API on the same origin.
  - `backend/main.py` enables CORS via `ALLOWED_ORIGINS` in `.env`, and `results.js` automatically falls back from `/api/analyze` to `http://127.0.0.1:8000/api/analyze`.

### Problem 6: Secret Hygiene & Frontend/Backend Sync Across Contributors
- **Issue:** API keys must never be committed or exposed to client JS, and `origin/main` received frontend updates (share modal, waitlist CTA, and renaming the 4th scorecard label to `audio & video quality` in `results.html` + `results.js`).
- **Solution:**
  - `.gitignore` excludes `.env`, `backend/cache.db`, and `__pycache__/`; `.env.example` holds dummy values only.
  - Note on `results.html` / `results.js` from `origin/main`: `results.js` currently maps `"audio & video quality": "cta_conversion"` in `METRIC_KEYS` to match `results.html` without breaking the backend JSON key `cta_conversion`.

---

## 5. API Contract

### `GET /api/health`
Returns `{"status": "ok"}`.

### `POST /api/analyze`
**Request:**
```json
{
  "url": "https://www.instagram.com/brandhandle/",
  "business_type": "clothing brand"
}
```

**Response (`200 OK`):**
```json
{
  "social": "@brandhandle",
  "type": "clothing brand",
  "data_mode": "live | partial | fallback",
  "overall_score": 62,
  "roast": "...",
  "scorecard": {
    "hook_strength": 54,
    "pacing_retention": 58,
    "brand_niche_fit": 74,
    "cta_conversion": 62
  },
  "scorecard_notes": {
    "hook_strength": "...",
    "pacing_retention": "...",
    "brand_niche_fit": "...",
    "cta_conversion": "..."
  },
  "seven_day_plan": [
    { "day": 1, "task": "...", "progress": 60 },
    { "day": 2, "task": "...", "progress": 65 },
    { "day": 3, "task": "...", "progress": 70 },
    { "day": 4, "task": "...", "progress": 75 },
    { "day": 5, "task": "...", "progress": 80 },
    { "day": 6, "task": "...", "progress": 85 },
    { "day": 7, "task": "...", "progress": 90 }
  ],
  "jammie_url": "https://jammie.ai"
}
```

---

## 6. Running & Testing Locally

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Set GEMINI_API_KEY in .env

# Run unified frontend + backend server
python3 -m uvicorn backend.main:app --host 127.0.0.1 --port 4173 --reload

# Run unit & API tests
python3 -m unittest discover -s tests -v
```


credits - Atharv Vhanalkar   
Author - @AtharvVhanalkar

