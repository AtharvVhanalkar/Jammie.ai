"""FastAPI application for Jammie rate-rost backend and static frontend."""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.ai_analyzer import analyze_with_ai_or_fallback
from backend.cache import MetadataCache
from backend.config import get_allowed_origins, get_rate_limit_per_minute
from backend.fetcher import fetch_target_metadata
from backend.normalizer import normalize_input

ROOT_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(title="jammie rate-rost api", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_cache = MetadataCache()
_rate_lock = threading.Lock()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _enforce_rate_limit(client_ip: str) -> None:
    limit = get_rate_limit_per_minute()
    now = time.time()
    window_start = now - 60.0
    with _rate_lock:
        bucket = _rate_buckets[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Rate limit exceeded. Please wait a minute before trying again.",
            )
        bucket.append(now)


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Instagram or YouTube URL or @handle")
    business_type: str = Field(..., min_length=1, description="Selected business category")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(payload: AnalyzeRequest, request: Request) -> dict:
    client_ip = request.client.host if request.client else "unknown"
    _enforce_rate_limit(client_ip)

    try:
        target = normalize_input(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    clean_type = (payload.business_type or "other").strip().lower()
    analysis_cache_key = f"analysis_v15:{target.cache_key}:{clean_type}"
    cached_analysis = _cache.get(analysis_cache_key)
    if cached_analysis is not None:
        return cached_analysis

    profile = await fetch_target_metadata(target, _cache)
    result = await analyze_with_ai_or_fallback(target, clean_type, profile)
    _cache.set(analysis_cache_key, result)
    return result


if ROOT_DIR.is_dir() and not os.getenv("VERCEL"):
    app.mount("/", StaticFiles(directory=str(ROOT_DIR), html=True), name="frontend")
